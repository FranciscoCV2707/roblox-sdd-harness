// Panel de lectura. El mismo protocolo sirve en los tres sistemas sin dependencias.
use std::{
    env,
    io::{self, BufRead, Write},
    process::Command,
    sync::mpsc,
    thread,
    time::Duration,
};

fn clean(s: &str, width: usize) -> String {
    s.chars().filter(|c| !c.is_control()).take(width).collect()
}

fn draw(input: &str, page: usize, color: bool) -> String {
    let paint = |n: u8, text: &str| {
        if color {
            format!("\x1b[1;{}m{}\x1b[0m", n, text)
        } else {
            text.to_owned()
        }
    };
    let mut out = vec![paint(
        36,
        "ROBLOX   /   SDD HARNESS                      MONITOR LOCAL",
    )];
    let mut agents = vec![];
    let mut tasks = vec![];
    let mut alerts = vec![];
    let mut bill = "Sin recibos de consumo".to_owned();
    for row in input.lines() {
        let fields: Vec<_> = row.split('\t').collect();
        match fields.as_slice() {
            ["load", cpu, cores, mem, disk, done, total, avg] => {
                let load = if *cpu == "?" {
                    format!("carga 1m {avg}")
                } else {
                    format!("{cpu}%")
                };
                out.push(format!(
                    "CPU {load} ({cores})    RAM libre {mem} MiB    Disco libre {disk} GiB"
                ));
                let pct = match (done.parse::<usize>(), total.parse::<usize>()) {
                    (Ok(a), Ok(b)) if b > 0 => a.min(b).saturating_mul(24) / b,
                    _ => 0,
                };
                out.push(format!(
                    "Tareas {done}/{total}     {}{}",
                    paint(32, &"━".repeat(pct)),
                    "·".repeat(24 - pct)
                ));
            }
            ["tokens", confirmed, reserved, open, count] => {
                bill=format!("Tokens conciliados {confirmed} ({count} recibos)    Reservados {reserved} ({open} sin recibo)");
            }
            ["agent", name, state, left, origin] => {
                let (tone, label) = match *state {
                    "included" => (32, "incluida"),
                    "exhausted" => (31, "agotada"),
                    _ => (33, "desconocida"),
                };
                let remaining = if *left == "?" {
                    "s/d".into()
                } else {
                    format!("{left}%")
                };
                agents.push(format!(
                    "{:<15} {}  {:>5}    {}",
                    clean(name, 15),
                    paint(tone, &format!("{label:<13}")),
                    remaining,
                    clean(origin, 32)
                ));
            }
            ["task", id, title, status, worker] => {
                tasks.push(format!(
                    "{:<10} {:<26} {:<15} {}",
                    clean(id, 10),
                    clean(title, 26),
                    clean(status, 15),
                    clean(worker, 14)
                ));
            }
            ["warning", note] => alerts.push(paint(33, &clean(note, 72))),
            _ => {}
        }
    }
    out.push(bill);
    out.push(paint(
        36,
        "\nCLIENTE         CUOTA          RESTANTE    FUENTE",
    ));
    out.extend(agents);
    let pages = tasks.len().saturating_add(5) / 6;
    let current = page % pages.max(1);
    out.push(paint(
        36,
        &format!(
            "\nID         TAREA                      ESTADO          AGENTE    {}/{}",
            current + 1,
            pages.max(1)
        ),
    ));
    if tasks.is_empty() {
        out.push("Aún no hay tareas.".into());
    }
    out.extend(tasks.into_iter().skip(current * 6).take(6));
    out.extend(alerts.into_iter().take(3));
    out.join("\n")
}

fn main() -> io::Result<()> {
    let args: Vec<_> = env::args().collect();
    let delay = args
        .get(2)
        .and_then(|v| v.parse::<u64>().ok())
        .unwrap_or(5)
        .clamp(2, 60);
    let once = args.iter().any(|v| v == "--once");
    let color = !once && env::var_os("NO_COLOR").is_none();
    let (tx, rx) = mpsc::channel();
    if !once {
        thread::spawn(move || {
            for line in io::stdin().lock().lines().map_while(Result::ok) {
                if tx.send(line).is_err() {
                    break;
                }
            }
        });
    }
    let mut page = 0usize;
    loop {
        let output = Command::new(args.get(1).expect("Falta la ruta de Python"))
            .args(["-X", "utf8", "harness.py", "panel", "--wire"])
            .output()?;
        if !output.status.success() {
            eprintln!("No se pudo actualizar. Revisa python harness.py panel --json");
            std::process::exit(1);
        }
        if !once {
            print!("\x1b[2J\x1b[H");
        }
        println!(
            "{}",
            draw(&String::from_utf8_lossy(&output.stdout), page, color)
        );
        if once {
            return Ok(());
        }
        print!("\n[n] siguiente   [Enter] actualizar   [q] salir    cada {delay} s > ");
        io::stdout().flush()?;
        match rx.recv_timeout(Duration::from_secs(delay)) {
            Ok(line) if line.trim() == "q" => break,
            Ok(line) if line.trim() == "n" => page += 1,
            Err(mpsc::RecvTimeoutError::Disconnected) => break,
            _ => {}
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn unknown_and_empty() {
        let out = draw(
            "load\t?\t4\t?\t90\t0\t0\t?\nagent\tcodex\tunknown\t?\tsin datos",
            0,
            false,
        );
        assert!(
            out.contains("desconocida") && out.contains("s/d") && out.contains("Aún no hay tareas")
        );
        assert!(!out.contains("0%"));
    }
    #[test]
    fn pagination_and_escapes() {
        let data = (0..7)
            .map(|n| format!("task\t{n}\tjuego{n}\tpending\t-\n"))
            .collect::<String>();
        assert!(!draw(&data, 0, false).contains("juego6"));
        assert!(draw(&data, 1, false).contains("juego6"));
        assert!(!clean("\x1b[2J", 4).contains('\x1b'));
    }
}
