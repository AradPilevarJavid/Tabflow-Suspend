#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::net::{TcpListener, TcpStream};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};
use tauri::{Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};

struct ServerProcess(Mutex<Option<Child>>);

fn reserve_port() -> Result<u16, Box<dyn std::error::Error>> {
    let listener = TcpListener::bind(("127.0.0.1", 0))?;
    Ok(listener.local_addr()?.port())
}

#[cfg(unix)]
fn configure_child(command: &mut Command) {
    use std::os::unix::process::CommandExt;
    unsafe {
        command.pre_exec(|| {
            if libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGTERM) != 0 {
                return Err(std::io::Error::last_os_error());
            }
            Ok(())
        });
    }
}

#[cfg(not(unix))]
fn configure_child(_command: &mut Command) {}

fn server_command(program: &str, port: &str) -> Command {
    let mut command = Command::new(program);
    command.args(["--no-browser", "--port", port]);
    command
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    configure_child(&mut command);
    command
}

fn spawn_server(port: u16) -> Result<Child, Box<dyn std::error::Error>> {
    let port_arg = port.to_string();
    if let Ok(server) = std::env::var("TABFLOW_GUI_SERVER") {
        return Ok(server_command(&server, &port_arg).spawn()?);
    }
    match server_command("tabflow-suspend-gui", &port_arg).spawn() {
        Ok(child) => Ok(child),
        Err(launcher_error) => {
            let python = std::env::var("TABFLOW_PYTHON").unwrap_or_else(|_| "python3".to_string());
            let mut command = Command::new(python);
            command.args(["-m", "tabflow.gui", "--no-browser", "--port", &port_arg]);
            command
                .stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(Stdio::null());
            configure_child(&mut command);
            command.spawn().map_err(|python_error| {
                let error: Box<dyn std::error::Error> = Box::new(std::io::Error::new(
                    std::io::ErrorKind::NotFound,
                    format!(
                        "could not start tabflow-suspend-gui ({launcher_error}) or python3 -m tabflow.gui ({python_error})"
                    ),
                ));
                error
            })
        }
    }
}

fn wait_until_ready(port: u16, child: &mut Child) -> Result<(), Box<dyn std::error::Error>> {
    let address = format!("127.0.0.1:{port}");
    let deadline = Instant::now() + Duration::from_secs(10);
    while Instant::now() < deadline {
        if let Some(status) = child.try_wait()? {
            return Err(format!("local workspace server exited early with {status}").into());
        }
        if TcpStream::connect_timeout(&address.parse()?, Duration::from_millis(200)).is_ok() {
            return Ok(());
        }
        std::thread::sleep(Duration::from_millis(50));
    }
    Err("timed out waiting for the local workspace server".into())
}

fn main() {
    let app = tauri::Builder::default()
        .setup(|app| {
            let port = reserve_port()?;
            let mut child = spawn_server(port)?;
            if let Err(error) = wait_until_ready(port, &mut child) {
                let _ = child.kill();
                let _ = child.wait();
                return Err(error);
            }
            app.manage(ServerProcess(Mutex::new(Some(child))));
            let url = format!("http://127.0.0.1:{port}/").parse()?;
            WebviewWindowBuilder::new(app, "main", WebviewUrl::External(url))
                .title("TabFlow-Suspend")
                .inner_size(1280.0, 900.0)
                .min_inner_size(900.0, 640.0)
                .build()?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("failed to build TabFlow-Suspend desktop window");

    app.run(|app_handle, event| {
        if let RunEvent::Exit = event {
            if let Some(state) = app_handle.try_state::<ServerProcess>() {
                if let Ok(mut guard) = state.0.lock() {
                    if let Some(mut child) = guard.take() {
                        let _ = child.kill();
                        let _ = child.wait();
                    }
                }
            }
        }
    });
}
