use std::fs::{self, File, OpenOptions};
use std::io::Write;
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::str::FromStr;
use std::sync::Mutex;
use std::thread;
use std::time::Duration;

use tauri::path::BaseDirectory;
use tauri::{AppHandle, Manager};

pub struct BackendProcess(pub Mutex<Option<Child>>);

const BACKEND_NAME: &str = "calibre-mcp-backend.exe";
// Registered as calibre-mcp-native. Not 10720: that is the source checkout's backend.
pub const BACKEND_PORT: u16 = 11328;
const BACKEND_TAG: &str = "calibre-mcp-backend-x86_64-pc-windows-msvc.exe";
const ENV_PORT: &str = "MCP_PORT";
const ENV_HOST: &str = "MCP_HOST";
const ENV_TAURI: &str = "CALIBRE_TAURI";
const ENV_DATA_DIR: &str = "CALIBRE_MCP_DATA_DIR";
#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

fn dev_backend_path() -> Option<PathBuf> {
    if !cfg!(debug_assertions) { return None; }
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("binaries").join(BACKEND_TAG);
    path.exists().then_some(path)
}

pub fn log_line(app: &AppHandle, message: &str) {
    eprintln!("[backend] {message}");
    if let Ok(dir) = app.path().app_log_dir() {
        let _ = fs::create_dir_all(&dir);
        let log_path = dir.join("backend-spawn.log");
        if let Ok(mut file) = OpenOptions::new().create(true).append(true).open(log_path) {
            let _ = writeln!(file, "{message}");
        }
    }
}

fn resolve_bundled_backend(app: &AppHandle) -> Result<PathBuf, String> {
    let mut tried = Vec::new();
    if let Ok(path) = app.path().resolve(BACKEND_NAME, BaseDirectory::Resource) {
        tried.push(path.display().to_string());
        if path.exists() { return Ok(path); }
    }
    let resources_path = format!("resources/{BACKEND_NAME}");
    if let Ok(path) = app.path().resolve(&resources_path, BaseDirectory::Resource) {
        tried.push(path.display().to_string());
        if path.exists() { return Ok(path); }
    }
    Err(format!("bundled backend missing (tried: {})", tried.join("; ")))
}

pub fn materialize_backend(app: &AppHandle) -> Result<PathBuf, String> {
    if let Some(dev_path) = dev_backend_path() {
        log_line(app, &format!("using dev backend: {}", dev_path.display()));
        return Ok(dev_path);
    }
    let bundled = resolve_bundled_backend(app)?;
    log_line(app, &format!("using bundled backend: {}", bundled.display()));
    // Strip Windows extended-length prefix
    let s = bundled.to_string_lossy().to_string();
    let clean = s.strip_prefix("\\\\?\\").map(PathBuf::from).unwrap_or(bundled.clone());
    Ok(clean)
}

#[cfg(windows)]
fn taskkill(args: &[&str]) {
    use std::os::windows::process::CommandExt;
    let _ = Command::new("taskkill.exe")
        .args(args)
        .creation_flags(CREATE_NO_WINDOW)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
}

/// Wait until the port can be bound; if it is taken, kill a leftover backend of this app.
///
/// Image-name only: never kill whoever owns the port (TAURI_PRODUCTION_PITFALLS.md section 15)
/// and never this app's own exe (section 16 #8). Only when the port is taken, because the same
/// exe can be another MCP client's stdio server ("Register in AI tools" in the installer).
fn free_port(port: u16) -> bool {
    for attempt in 0..240 {
        // The same bind the backend is about to do.
        if TcpListener::bind(("127.0.0.1", port)).is_ok() {
            return true;
        }
        if attempt == 0 {
            #[cfg(windows)]
            taskkill(&["/F", "/T", "/IM", BACKEND_NAME]);
        }
        thread::sleep(Duration::from_millis(500));
    }
    false
}

/// A onefile backend is two processes, so end the whole tree.
pub fn stop_managed_child(state: &BackendProcess) {
    if let Some(mut child) = state.0.lock().unwrap().take() {
        #[cfg(windows)]
        taskkill(&["/F", "/T", "/PID", &child.id().to_string()]);
        let _ = child.kill();
        let _ = child.wait();
    }
}

pub fn spawn_backend(app: AppHandle, state: &BackendProcess) -> Result<String, String> {
    stop_managed_child(state);

    if !free_port(BACKEND_PORT) {
        let msg = format!("port {BACKEND_PORT} is held by another program");
        log_line(&app, &msg);
        return Err(msg);
    }

    let backend_path = materialize_backend(&app)?;
    // Settings and logs live under the OS app-data dir: an update never wipes them.
    // An optional .env in this folder is read by the backend (see .env.example).
    let data_dir = app.path().app_data_dir().map_err(|e| format!("no app data folder: {e}"))?;
    fs::create_dir_all(&data_dir).map_err(|e| format!("cannot create {}: {e}", data_dir.display()))?;

    log_line(&app, &format!("spawning {} on port {} (data {})", backend_path.display(), BACKEND_PORT, data_dir.display()));

    let mut command = Command::new(&backend_path);
    command
        // Not executable_dir(): that is Linux only, and Windows refuses to start a process in "".
        .current_dir(&data_dir)
        .env(ENV_PORT, BACKEND_PORT.to_string())
        .env(ENV_HOST, "127.0.0.1")
        .env(ENV_TAURI, "1")
        .env("MCP_TRANSPORT", "http")
        .env("MCP_USE_HTTP", "false")
        .env(ENV_DATA_DIR, data_dir.to_string_lossy().to_string())
        .stdin(Stdio::null())
        .stdout(Stdio::null()); // stdout to NUL - pipe buffer hangs the backend

    // Redirect stderr to a file so we can see crash tracebacks
    let stderr_path = app.path().app_log_dir().ok().map(|d| {
        let _ = fs::create_dir_all(&d);
        d.join("backend-stderr.log")
    });
    if let Some(ref p) = stderr_path {
        if let Ok(f) = File::create(p) {
            command.stderr(f);
        } else {
            command.stderr(Stdio::null());
        }
    } else {
        command.stderr(Stdio::null());
    }

    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(CREATE_NO_WINDOW);
    }

    let child = command
        .spawn()
        .map_err(|e| format!("Failed to spawn {}: {e}", backend_path.display()))?;

    // Store child in managed state
    state.0.lock().unwrap().replace(child);

    Ok(format!("Backend starting on port {BACKEND_PORT}"))
}

/// Wait until the backend answers. Uvicorn only listens once startup is finished, so an
/// open port means the pages can load. Fails at once when the backend has ended.
pub fn wait_until_ready(app: &AppHandle, state: &BackendProcess) -> Result<(), String> {
    let addr = SocketAddr::from_str(&format!("127.0.0.1:{BACKEND_PORT}")).unwrap();
    for _ in 0..300 {
        if TcpStream::connect_timeout(&addr, Duration::from_millis(500)).is_ok() {
            log_line(app, &format!("backend is listening on port {BACKEND_PORT}"));
            return Ok(());
        }
        if let Some(child) = state.0.lock().unwrap().as_mut() {
            if let Ok(Some(status)) = child.try_wait() {
                return Err(format!("the backend ended during start ({status})"));
            }
        }
        thread::sleep(Duration::from_millis(500));
    }
    Err(format!("the backend did not answer on port {BACKEND_PORT}"))
}
