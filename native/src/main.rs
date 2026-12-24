#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod backend;

use backend::{log_line, spawn_backend, stop_managed_child, wait_until_ready, BackendProcess, BACKEND_PORT};
use tauri::Manager;

/// Start the backend, then replace the start page (ui/index.html) with the app's pages,
/// which the backend serves. A failure is shown on the start page.
fn start(app: tauri::AppHandle) {
    let state = app.state::<BackendProcess>();
    let result = spawn_backend(app.clone(), &state).and_then(|_| wait_until_ready(&app, &state));
    let Some(window) = app.get_webview_window("main") else {
        return;
    };
    match result {
        Ok(()) => {
            let url = format!("http://127.0.0.1:{BACKEND_PORT}/app/");
            let _ = window.navigate(tauri::Url::parse(&url).unwrap());
        }
        Err(message) => {
            log_line(&app, &format!("start failed: {message}"));
            let logs = app
                .path()
                .app_log_dir()
                .map(|d| d.display().to_string())
                .unwrap_or_default();
            let text = serde_json::to_string(&format!(
                "Calibre MCP could not start: {message}. Logs: {logs}"
            ))
            .unwrap();
            let _ = window.eval(&format!("window.showError({text})"));
        }
    }
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_fs::init())
        .plugin(tauri_plugin_process::init())
        .manage(BackendProcess(std::sync::Mutex::new(None)))
        .setup(|app| {
            let handle = app.handle().clone();
            std::thread::spawn(move || start(handle));
            #[cfg(debug_assertions)]
            if let Some(window) = app.get_webview_window("main") {
                window.open_devtools();
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error building tauri application")
        .run(|app, event| {
            if matches!(event, tauri::RunEvent::Exit | tauri::RunEvent::ExitRequested { .. }) {
                stop_managed_child(&app.state::<BackendProcess>());
            }
        });
}
