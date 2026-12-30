"""Taller local. Tk solo se importa al abrir la aplicación de escritorio."""
from datetime import datetime
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import subprocess
import sys
from threading import Thread

from . import art, labrecipe, labworld, toolchain as tc, uispec

MODES = {"Automático": "auto", "Recorrido": "route", "Recolección": "collect", "Cooperativo": "team"}
LAYOUTS = {"Automático": "auto", "Sendero": "trail", "Anillo": "ring", "Plaza": "court"}
FAMILIES = {"Automático": "auto", "Expedición": "journal", "Órbita": "orbit", "Deporte": "sport",
            "Cocina": "kitchen", "Terminal": "terminal", "Tycoon": "tycoon",
            "Suspenso": "shadow", "Arcade": "arcade", "Clásico": "classic"}
OPEN = ("index.html", "game.rbxlx", "game.zip")
DATA = ("LEEME.md", "report.json", "simulation.json", "recipe.json", "mechanics.json", "scene.json",
        "world.json", "default.project.json")
INPUTS = {"recipe": "Receta", "mechanics": "Mecánicas", "scene": "Escena"}
LUAU = ("LabConfig.luau", "Mechanics.luau", "Rules.luau", "Game.server.luau", "HUD.client.luau", "check.luau")
TEXT = DATA + LUAU
FALLBACK = 'Usa una sesión gráfica con Tk o ejecuta python harness.py lab build viaje --prompt "Ruta de exploración".'


def number(value, label, low, high):
    if not re.fullmatch("[0-9]{1,6}", value) or not low <= int(value) <= high:
        raise ValueError(f"{label} debe estar entre {low} y {high}.")
    return str(int(value))


def json_input(value):
    """No resolver antes de art.local. Un enlace a otro archivo del proyecto tampoco es un selector válido."""
    path = Path(value)
    if path.is_absolute():
        try:
            path = path.relative_to(tc.ROOT)
        except ValueError:
            raise ValueError("Elige un archivo JSON dentro del proyecto.") from None
    relative = path.as_posix()
    if path.suffix.lower() != ".json" or not art.local(relative).is_file():
        raise ValueError("Elige un archivo JSON existente del proyecto.")
    return relative


def build_args(key, prompt="", title="", mode="auto", family="auto", count="auto", players="auto",
               seed="auto", from_plan=False, layout="auto", recipe="", mechanics="", scene="", editor=False):
    args = ["lab", "editor" if editor else "build", uispec.identifier(key.strip())]
    if len(prompt) > 2000:
        raise ValueError("Describe tu idea en un máximo de 2000 caracteres.")
    prompt = " ".join(prompt.split())
    title = title.strip()
    if len(title) > 48 or not title.isprintable() or not prompt.isprintable():
        raise ValueError("Revisa los caracteres de control y el límite de 48 caracteres del título.")
    if scene and layout != "auto":
        raise ValueError("El mapa fija las posiciones. Elige Distribución automática.")
    if recipe and (prompt or from_plan):
        raise ValueError("Al cargar una receta, desactiva la idea y el plan.")
    if not any((from_plan, prompt, recipe, mechanics, scene)) and mode == "auto":
        raise ValueError("Describe una idea, elige una modalidad, añade un JSON o usa el plan del proyecto.")
    for field, path in (("recipe", recipe), ("mechanics", mechanics), ("scene", scene)):
        if path:
            args.append("--" + field + "=" + json_input(path))
    if mode not in MODES.values() or family not in FAMILIES.values() or layout not in LAYOUTS.values():
        raise ValueError("Revisa la modalidad, el estilo y la distribución.")
    if from_plan:
        args.append("--from-plan")
    if prompt:
        args.append("--prompt=" + prompt)
    if title:
        args.append("--title=" + title)
    for key, value in (("mode", mode), ("family", family), ("layout", layout)):
        if value != "auto":
            args.extend(["--" + key, value])
    if count != "auto":
        args.extend(["--count", number(count, "Objetivos", 3, 16)])
    if players != "auto":
        args.extend(["--players", number(players, "Jugadores", 1, 16)])
    if seed != "auto":
        args.extend(["--seed", number(seed, "Semilla", 0, 999999)])
    return args


def report_path(relative):
    match = re.fullmatch(r"build/lab/([a-z][a-z0-9-]{0,39})/run-[A-Za-z0-9_-]+/report\.json", relative)
    if not match:
        raise ValueError("Elige un informe de una ejecución del laboratorio.")
    uispec.identifier(match[1])
    path = art.local(relative)
    if not path.is_file():
        raise ValueError("El informe ya no está disponible.")
    return path


def history():
    """Se enumeran solo directorios propios, sin seguir enlaces ni leer contenido de terceros."""
    base = art.local("build/lab")
    rows = []
    if base.is_dir():
        for folder in base.iterdir():
            try:
                uispec.identifier(folder.name)
                safe = art.local("build/lab/" + folder.name)
                if not safe.is_dir():
                    continue
                for path in safe.glob("run-*"):
                    rel = (path / "report.json").relative_to(tc.ROOT).as_posix()
                    try:
                        rows.append((report_path(rel).stat().st_mtime, rel))
                    except (ValueError, OSError):
                        continue
            except (ValueError, OSError):
                continue
    return sorted(rows, reverse=True)[:60]


def artifact(report, name):
    if name not in OPEN + TEXT:
        raise ValueError("Selecciona un archivo del prototipo.")
    report_path(report)
    result = art.local(report.rsplit("/", 1)[0] + "/" + name)
    if not result.is_file():
        raise ValueError("No se encontró el archivo seleccionado.")
    return result


def verified(report):
    from . import lab
    report_path(report)
    data = lab.checked(report)
    if data.get("passed") is not True:
        raise ValueError("Revisa la ejecución antes de abrir los resultados.")
    return data


def preview(report, name):
    if name not in TEXT:
        raise ValueError("Elige un archivo de texto.")
    checked = verified(report)
    if name != "report.json" and name not in checked["hashes"]:
        raise ValueError("El archivo no forma parte de la ejecución verificada.")
    with artifact(report, name).open("r", encoding="utf-8", errors="replace") as file:
        text = file.read(64001)
    return text[:64000] + ("\n\n… Vista truncada a 64000 caracteres." if len(text) > 64000 else "")


def invoke(args):
    """El usuario elige datos de formulario. Nunca se usa un intérprete de órdenes."""
    if args[:2] == ["lab", "check"] and len(args) == 3:
        report_path(args[2])
    elif len(args) > 2 and args[0] == "lab" and args[1] in ("build", "editor"):
        uispec.identifier(args[2])
        for item in args[3:]:
            flag, separator, value = item.partition("=")
            if separator and flag in {"--" + field for field in INPUTS}:
                if json_input(value) != value:
                    raise ValueError("El archivo debe ser relativo a este proyecto.")
                continue
            if (item.startswith("-") and not item.startswith(("--prompt=", "--title="))
                    and item not in ("--mode", "--family", "--layout", "--count", "--players", "--seed", "--from-plan")):
                raise ValueError("La aplicación solo admite opciones del generador local.")
    elif args != ["doctor", "--json"]:
        raise ValueError("Acción del laboratorio no reconocida.")
    result = subprocess.run([sys.executable, "-E", "-s", "-X", "utf8", str(tc.ROOT / "harness.py"), *args],
                            cwd=tc.ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", shell=False, timeout=240,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                            env={**os.environ, "RBX_ASSETS_OFFLINE": "1", "RBX_SKILLS_OFFLINE": "1"})
    if result.returncode and args[0] != "doctor":
        raise ValueError((result.stderr or result.stdout or "La tarea se interrumpió.")[-2400:])
    data = json.loads(result.stdout)
    if not isinstance(data, dict):
        raise ValueError("El laboratorio devolvió una respuesta inesperada.")
    if args[0] == "doctor":
        return data
    if args[1] == "editor":
        return open_editor(args[2], data)
    path = data.get("report")
    if (not isinstance(path, str) or data.get("passed") is not True
            or (args[1] == "build" and not path.startswith(f"build/lab/{args[2]}/"))
            or (args[1] == "check" and path != args[2])):
        raise ValueError("El resultado no corresponde a la ejecución solicitada.")
    if args[1] == "build":
        verified(path)
    return path, data


def open_editor(key, data):
    from . import labeditor
    path = data.get("editor")
    prefix = "build/lab/" + uispec.identifier(key) + "/"
    if (data.get("passed") is not True or not isinstance(path, str)
            or not re.fullmatch(re.escape(prefix) + r"editor-[A-Za-z0-9_-]+/index\.html", path)):
        raise ValueError("El editor no corresponde al proyecto solicitado.")
    folder = path.rsplit("/", 1)[0]
    expected = {"recipeFile": folder + "/recipe.json", "sceneFile": folder + "/scene.json"}
    if any(data.get(k) != value or not art.local(value).is_file() for k, value in expected.items()):
        raise ValueError("Faltan archivos del editor o están fuera de su carpeta.")
    target = art.local(path)
    checked = labeditor.checked(path)
    if (not target.is_file() or checked.get("passed") is not True or checked.get("editor") != path
            or any(checked.get(k) != value for k, value in expected.items())):
        raise ValueError("El editor cambió después de generarse.")
    _open(str(art.local(path)))
    return checked


def launch(report, name):
    if name not in OPEN:
        raise ValueError("El código fuente se consulta dentro del lector.")
    verified(report)
    _open(str(artifact(report, name)))


def _open(target):
    if os.name == "nt":
        os.startfile(target)
    else:
        subprocess.Popen(["/usr/bin/open" if sys.platform == "darwin" else "xdg-open", target],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=False)


def diagnostics(data):
    lines = ["Entorno de desarrollo", "", f"{data['system']}   ·   Python {data['python']}", ""]
    for check in data["checks"]:
        status = "OK" if check["ok"] else "Falta" if check["required"] else "Opcional"
        lines.append(f"{status:<10} {check['name']}")
        if check["required"] and not check["ok"]:
            lines.append("           " + check["action"])
    return "\n".join(lines)


def draw_map(canvas, spec, width, height, world=None):
    """Proyecta X/Z en el plano con la misma distribución que usa el generador."""
    canvas.delete("all")
    if not spec or min(width, height) < 90:
        return
    if world is None:
        world = labworld.layout(spec)
    palette = world["palette"]
    scale = min((width - 20) / world["width"], (height - 20) / world["depth"])
    cx, cy = width / 2, height / 2
    w, h = scale * world["width"] / 2, scale * world["depth"] / 2
    canvas.create_rectangle(cx-w, cy-h, cx+w, cy+h, outline=palette["floor"], width=2, fill=palette["panel"])
    for prop in world.get("props", []):
        x, z = cx + prop["x"] * scale, cy + prop["z"] * scale
        dx, dz = prop["w"] * scale / 2, prop["d"] * scale / 2
        canvas.create_rectangle(x-dx, z-dz, x+dx, z+dz, fill=prop["color"], outline=palette["floor"])
    start, *points = [(cx+p["x"]*scale, cy+p["z"]*scale) for p in [world["start"], *world["targets"]]]
    if spec["mode"] == "route":
        canvas.create_line(start, *points, fill=palette["text"], width=2, dash=(3, 5))
    radius = min(15, world["separation"] * scale * .37)
    for i, (x, y) in enumerate(points, 1):
        canvas.create_oval(x-radius, y-radius, x+radius, y+radius, fill=palette["accent"], outline="")
        if radius >= 7:
            canvas.create_text(x, y, text=str(i), fill=palette["panel"], font=("TkDefaultFont", -int(radius), "bold"))
    x, y = start
    canvas.create_polygon(x, y-radius, x+radius, y+radius, x, y+radius*.6, x-radius, y+radius,
                          fill=palette["text"], outline="")


def setup_style(root, ttk):
    base, card, input_bg = "#10171E", "#18232D", "#0E161E"
    fg, accent, muted = "#ECF2F6", "#82E6B2", "#A5BCCD"
    root.configure(background=base)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=card, foreground=fg, bordercolor="#384955",
                    darkcolor=card, lightcolor=card, focuscolor=accent, padding=2)
    style.configure("Root.TFrame", background=base)
    style.configure("Banner.TLabel", background=base, foreground=fg, font=("TkDefaultFont", 17, "bold"))
    style.configure("Meta.TLabel", background=base, foreground=accent)
    style.configure("Info.TLabel", foreground=muted)
    style.configure("Title.TLabel", foreground=accent, font=("TkDefaultFont", 11, "bold"))
    for kind in ("TEntry", "TCombobox"):
        style.configure(kind, fieldbackground=input_bg, padding=5, insertcolor=fg, arrowcolor=accent)
        style.map(kind, fieldbackground=[("readonly", input_bg)], foreground=[("readonly", fg)])
    style.configure("TButton", background="#263949", padding=(8, 6))
    style.map("TButton", background=[("active", "#3B5365")], foreground=[("disabled", "#8497A5")])
    style.configure("Action.TButton", background=accent, foreground=base, padding=(12, 9))
    style.map("Action.TButton", background=[("disabled", "#354451"), ("active", "#A5F4CE")],
              foreground=[("disabled", muted)])
    style.map("TCheckbutton", background=[("active", "#263949")])
    style.configure("Treeview", background=input_bg, fieldbackground=input_bg, rowheight=26)
    style.map("Treeview", background=[("selected", "#285046")], foreground=[("selected", fg)])
    style.configure("TNotebook.Tab", padding=(10, 5))
    style.map("TNotebook.Tab", background=[("selected", "#285046"), ("active", "#263949")],
              foreground=[("disabled", muted), ("selected", accent)])
    style.configure("Horizontal.TProgressbar", background=accent, troughcolor=base)
    root.option_add("*TCombobox*Listbox.background", card)
    root.option_add("*TCombobox*Listbox.foreground", fg)
    return dict(bg=input_bg, fg=fg, insertbackground=fg, selectbackground="#28634D",
                relief="flat", padx=10, pady=9, highlightcolor=accent, highlightbackground="#384955",
                highlightthickness=1, undo=False, wrap="word")


class Desktop:
    def __init__(self, root, tk, ttk):
        from tkinter import messagebox, scrolledtext

        self.root, self.messagebox, self.queue = root, messagebox, Queue()
        self.busy, self.report, self.spec, self.world = False, None, None, None
        self.outputs = []
        root.title("Laboratorio de Roblox · SDD Harness")
        root.geometry(f"{min(root.winfo_screenwidth()-42,1120)}x{min(root.winfo_screenheight()-96,730)}")
        root.minsize(790, 575)
        text_style = setup_style(root, ttk)
        main = ttk.Frame(root, style="Root.TFrame", padding=14)
        main.pack(fill="both", expand=True)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(1, weight=1)
        ttk.Label(main, text="Laboratorio de Roblox", style="Banner.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 10))
        ttk.Label(main, text=f"LOCAL    /    SDD  {tc.VERSION}", style="Meta.TLabel").grid(row=0, column=1, sticky="e")
        actions = ttk.Frame(main, padding=8)
        actions.grid(row=1, column=0, sticky="ns", padx=(0, 10))
        actions.columnconfigure((0, 1), weight=1)
        actions.rowconfigure(0, weight=1)
        self.inputs = ttk.Notebook(actions)
        self.inputs.grid(row=0, column=0, columnspan=2, sticky="nsew")
        left = ttk.Frame(self.inputs, padding=6)
        self.inputs.add(left, text="01   Partida")
        files = ttk.Frame(self.inputs, padding=10)
        self.inputs.add(files, text="Archivos JSON")
        left.columnconfigure((0, 1), weight=1)
        left.rowconfigure(4, weight=1)
        self.fields, self.controls = {}, {}
        def field(label, key, default, row, col, choices=()):
            ttk.Label(left, text=label, style="Info.TLabel").grid(row=row, column=col, sticky="w", pady=(7, 0))
            var = self.fields[key] = tk.StringVar(root, value=default)
            config = dict(textvariable=var, width=14)
            widget = (ttk.Combobox(left, state="readonly", values=choices, **config) if choices
                      else ttk.Entry(left, **config))
            widget.grid(row=row+1, column=col, sticky="ew", padx=(0, 6) if not col else (6, 0))
            self.controls[key] = widget
        field("Identificador", "key", "viaje", 1, 0)
        field("Título opcional", "title", "", 1, 1)
        ttk.Label(left, text="Describe el objetivo y el ambiente", style="Info.TLabel").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(12, 4))
        self.prompt = tk.Text(left, width=32, height=3, font="TkDefaultFont", **text_style)
        self.prompt.grid(row=4, column=0, columnspan=2, sticky="nsew")
        self.prompt.insert("1.0", "Sigue un sendero por el bosque y activa 6 balizas en orden.")
        self.prompt.bind("<Tab>", lambda e: (e.widget.tk_focusNext().focus_set(), "break")[1])
        self.plan = tk.BooleanVar(root, value=False)
        self.plan_button = ttk.Checkbutton(left, text="Tomar el plan del proyecto", variable=self.plan,
                                          command=self.source)
        self.plan_button.grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 0))
        field("Modalidad", "mode", "Automático", 6, 0, tuple(MODES))
        field("Estilo", "family", "Automático", 6, 1, tuple(FAMILIES))
        field("Objetivos", "count", "Auto", 8, 0, ("Auto", *map(str, range(3, 17))))
        field("Jugadores simulados", "players", "Auto", 8, 1, ("Auto", *map(str, range(1, 17))))
        field("Semilla", "seed", "Auto", 10, 0)
        field("Distribución", "layout", "Automático", 10, 1, tuple(LAYOUTS))
        self.files, self.selectors = {}, []
        files.columnconfigure(0, weight=1)
        ttk.Label(files, text="Datos del proyecto", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(files, text="La receta sustituye a la idea o al plan. Elige Auto para conservar sus valores.",
                  wraplength=260, style="Info.TLabel").grid(row=1, column=0, sticky="w", pady=(4, 8))
        for i, (key, text) in enumerate(INPUTS.items()):
            row = ttk.Frame(files)
            row.grid(row=i+2, column=0, sticky="ew", pady=(0, 8))
            row.columnconfigure(0, weight=1)
            ttk.Label(row, text=text, style="Info.TLabel").grid(row=0, column=0, sticky="w")
            variable = self.files[key] = tk.StringVar(root)
            path = ttk.Entry(row, textvariable=variable, state="readonly", width=24)
            path.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(3, 0))
            add = ttk.Button(row, text="Elegir…", command=lambda k=key: self.pick(k))
            add.grid(row=0, column=1, padx=4)
            clear = ttk.Button(row, text="Quitar", command=lambda k=key: self.pick(k, clear=True))
            clear.grid(row=0, column=2)
            self.selectors.extend((add, clear))
        ttk.Label(files, text="Guarda el mapa del editor en el proyecto y selecciónalo en Escena.",
                  wraplength=260, style="Info.TLabel").grid(row=5, column=0, sticky="w", pady=(4, 0))
        self.editor = ttk.Button(actions, text="Editar escenario", command=lambda: self.build(editor=True))
        self.editor.grid(row=1, column=0, sticky="ew", padx=(0, 3), pady=(8, 0))
        self.create = ttk.Button(actions, text="Generar y probar", command=self.build, style="Action.TButton")
        self.create.grid(row=1, column=1, sticky="ew", padx=(3, 0), pady=(8, 0))
        right = ttk.Frame(main, padding=14)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)
        ttk.Label(right, text="02    Historial y pruebas", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        self.inspect = ttk.Button(right, text="Diagnóstico", command=self.doctor)
        self.inspect.grid(row=0, column=1, sticky="e")
        self.listbox = ttk.Combobox(right, state="readonly", width=12)
        self.listbox.grid(row=1, column=0, sticky="ew", pady=10)
        self.listbox.bind("<<ComboboxSelected>>", self.choose)
        self.recheck = ttk.Button(right, text="Verificar", command=self.check)
        self.recheck.grid(row=1, column=1, padx=(8, 0))
        self.tabs = ttk.Notebook(right)
        self.tabs.grid(row=2, column=0, columnspan=2, sticky="nsew")
        split = ttk.PanedWindow(self.tabs, orient="horizontal")
        self.tabs.add(split, text="Pruebas y archivos")
        board = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(board, text="Plano del mapa", state="disabled")
        self.caption = tk.StringVar(root)
        ttk.Label(board, textvariable=self.caption, style="Title.TLabel", wraplength=370).pack(anchor="w")
        ttk.Label(board, text="Triángulo de salida, balizas circulares y objetos en rectángulos.",
                  style="Info.TLabel", wraplength=370).pack(anchor="w", pady=(0, 5))
        canvas = self.canvas = tk.Canvas(board, width=120, height=100, bg=text_style["bg"], highlightthickness=0)
        canvas.bind("<Configure>", lambda e: draw_map(canvas, self.spec, e.width, e.height, self.world))
        canvas.pack(fill="both", expand=True)
        explorer = ttk.Frame(split)
        self.tree = ttk.Treeview(explorer, show="tree", selectmode="browse", height=8)
        self.tree.column("#0", width=182, minwidth=80)
        self.tree.bind("<<TreeviewSelect>>", self.read)
        scroll = ttk.Scrollbar(explorer, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        split.add(explorer, weight=0)
        reader = ttk.Frame(split)
        self.viewer = scrolledtext.ScrolledText(reader, height=9, width=24, state="disabled", font="TkFixedFont", **text_style)
        self.viewer.pack(expand=True, fill="both")
        split.add(reader, weight=1)
        bar = ttk.Frame(right)
        bar.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        for col, (name, text) in enumerate(zip(OPEN, ("Vista web", "Abrir lugar", "Abrir ZIP"))):
            bar.columnconfigure(col, weight=1)
            btn = ttk.Button(bar, text=text, command=lambda n=name: self.open(n))
            btn.grid(row=0, column=col, sticky="ew", padx=2)
            self.outputs.append(btn)
        self.status = tk.StringVar(root, value="Listo para generar un prototipo local.")
        ttk.Label(main, style="Meta.TLabel", textvariable=self.status, wraplength=700).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(9, 3))
        self.progress = ttk.Progressbar(main, mode="indeterminate")
        self.progress.grid(row=3, column=0, columnspan=2, sticky="ew")
        self.display("Empieza con una idea, el plan o tus archivos JSON. Abre Editar escenario para mover las balizas "
                     "y diseñar el mapa.\n\nGenera el lugar con Rojo y comprueba las reglas "
                     "con Lune. Después, abre el lugar en Roblox Studio para probar la experiencia.\n\n"
                     "Ctrl + Enter genera un prototipo. El historial y los archivos se consultan localmente.")
        self.refresh()
        self.buttons()
        root.bind("<Control-Return>", lambda event: self.build())
        root.bind("<F5>", lambda event: self.doctor())
        root.protocol("WM_DELETE_WINDOW", self.close)

    def display(self, text):
        self.tabs.select(0)
        self.viewer.configure(state="normal")
        self.viewer.delete("1.0", "end")
        self.viewer.insert("1.0", text)
        self.viewer.configure(state="disabled")

    def refresh(self):
        self.history = history()
        values = [f"{datetime.fromtimestamp(stamp):%d/%m %H:%M}   ·   {path.split('/')[2]}   /   {path.split('/')[3]}"
                  for stamp, path in self.history]
        self.listbox.configure(values=values)
        self.listbox.set("")
        for i, (_, path) in enumerate(self.history):
            if path == self.report:
                self.listbox.current(i)
                break

    def buttons(self):
        for btn in (self.create, self.editor, self.inspect, *self.selectors):
            btn.configure(state="disabled" if self.busy else "normal")
        self.listbox.configure(state="disabled" if self.busy else "readonly")
        for btn in (*self.outputs, self.recheck):
            btn.configure(state="normal" if self.report and not self.busy else "disabled")

    def reset(self):
        self.report, self.spec, self.world = None, None, None
        self.tabs.select(0)
        self.tabs.tab(1, state="disabled")
        self.tree.delete(*self.tree.get_children())
        self.buttons()

    def error(self, exc):
        self.status.set("Se requiere atención. Revisa el detalle.")
        self.display(str(exc) + "\n\nPuedes ejecutar Diagnóstico para comprobar el entorno.")

    def start(self, label, fn, finish):
        if self.busy:
            return
        self.busy = True
        self.buttons()
        self.status.set(label)
        self.progress.start(18)
        def worker():
            try:
                self.queue.put((True, fn()))
            except Exception as exc:
                self.queue.put((False, exc))
        def poll():
            try:
                ok, result = self.queue.get_nowait()
            except Empty:
                self.root.after(100, poll)
                return
            self.busy = False
            self.progress.stop()
            self.buttons()
            if not ok:
                self.error(result)
                return
            try:
                finish(result)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                self.error(exc)
        Thread(target=worker, daemon=True).start()
        self.root.after(100, poll)

    def source(self):
        recipe = bool(self.files["recipe"].get())
        self.plan_button.configure(state="disabled" if recipe else "normal")
        self.prompt.configure(state="disabled" if recipe or self.plan.get() else "normal")
        total = sum(bool(v.get()) for v in self.files.values())
        self.inputs.tab(1, text="Archivos JSON" + (f" ({total})" if total else ""))

    def pick(self, key, clear=False):
        from tkinter import filedialog
        if self.busy:
            return
        value = ""
        if not clear:
            chosen = filedialog.askopenfilename(parent=self.root, title=INPUTS[key], initialdir=str(tc.ROOT),
                                                filetypes=[("JSON", "*.json")])
            if not chosen:
                return
            try:
                value = json_input(chosen)
            except (OSError, ValueError) as exc:
                self.error(exc)
                return
        self.files[key].set(value)
        if key == "scene":
            if value:
                self.fields["layout"].set("Automático")
            self.controls["layout"].configure(state="disabled" if value else "readonly")
        self.source()
        self.status.set(f"{INPUTS[key]}   ·   " + (value or "Sin archivo"))

    def build(self, editor=False):
        if self.busy:
            return
        inputs = {key: var.get() for key, var in self.files.items()}
        plan = self.plan.get() and not inputs["recipe"]
        args = {key: var.get() for key, var in self.fields.items()}
        args.update(mode=MODES[args["mode"]], family=FAMILIES[args["family"]], layout=LAYOUTS[args["layout"]],
                    count=args["count"].lower(), players=args["players"].lower(), seed=args["seed"].strip().lower(),
                    prompt="" if plan or inputs["recipe"] else self.prompt.get("1.0", "end-1c"), from_plan=plan)
        try:
            request = build_args(**args, **inputs, editor=editor)
        except (ValueError, OSError) as exc:
            self.error(exc)
            return
        self.reset()
        self.listbox.set("")
        if editor:
            self.start("Comprobando el editor del escenario…", lambda: invoke(request), self.editor_ready)
        else:
            self.start("Generando y probando la partida…", lambda: invoke(request), self.show)

    def editor_ready(self, result):
        self.display("Editor local verificado.\n\nGuarda el JSON del escenario dentro del proyecto. "
                     "En Archivos JSON elige Escena y pulsa Generar y probar. Para repetir los demás ajustes, "
                     "elige también la receta base.\n\nReceta\n" + result["recipeFile"]
                     + "\n\nEscena inicial\n" + result["sceneFile"])
        self.status.set("Solicitud de apertura enviada al navegador   ·   " + result["editor"])

    def choose(self, event):
        index = self.listbox.current()
        if index >= 0 and not self.busy:
            path = self.history[index][1]
            self.reset()
            self.start("Verificando archivos del historial…", lambda: (path, verified(path)), self.show)

    def show(self, response):
        path, result = response
        self.spec = labrecipe.validate(result["recipe"])
        self.world = labworld.layout(self.spec)
        self.report = path
        self.refresh()
        self.tree.delete(*self.tree.get_children())
        for group, names in (("Datos", DATA), ("Luau", LUAU)):
            item = self.tree.insert("", "end", text=group, open=True)
            for name in names:
                if name != "report.json" and name not in result["hashes"]:
                    continue
                try:
                    artifact(path, name)
                except (ValueError, OSError):
                    continue
                self.tree.insert(item, "end", iid=name, text=name)
        self.buttons()
        sim = result["simulation"]
        economy = f"Saldo final            {sim['balance']}\nPuntos                 {sim['score']}\n" if "score" in sim else ""
        self.display(f"{self.spec['title']}\n\nPruebas locales superadas\n"
                     f"Jugadores simulados    {sim['players']}\nComprobaciones         {sim['assertions']}\n"
                     f"Acciones aceptadas     {sim['accepted']}\nAcciones rechazadas    {sim['rejected']}\n"
                     f"{economy}Reinicio comprobado\n\nPrueba el lugar en Studio antes de integrarlo.\n\n"
                     "Lee LEEME.md para continuar. Los detalles están en report.json.")
        self.caption.set(f"{self.spec['title']}   ·   {self.spec['count']} balizas\n{labworld.goal(self.spec)}")
        self.tabs.tab(1, state="normal")
        self.tabs.select(1)
        draw_map(self.canvas, self.spec, self.canvas.winfo_width(), self.canvas.winfo_height(), self.world)
        self.status.set("Pruebas locales superadas   ·   Studio pendiente   ·   " + path)

    def read(self, event):
        if self.busy or not self.report or not self.tree.selection():
            return
        name = self.tree.selection()[0]
        if name in TEXT:
            report = self.report
            def finish(text):
                self.display(text)
                self.status.set(f"Solo lectura   ·   {name}")
            self.start("Comprobando la vista previa…", lambda: preview(report, name), finish)

    def check(self):
        if self.report:
            args = ["lab", "check", self.report]
            self.reset()
            self.start("Repitiendo la verificación…", lambda: invoke(args), self.show)

    def doctor(self):
        def finish(data):
            self.display(diagnostics(data))
            self.status.set("Diagnóstico completado. No se realizaron instalaciones.")
        self.start("Revisando herramientas locales…", lambda: invoke(["doctor", "--json"]), finish)

    def open(self, name):
        if self.report:
            target = self.report
            self.start("Comprobando el archivo…", lambda: launch(target, name),
                       lambda _: self.status.set("Solicitud de apertura enviada al sistema."))

    def close(self):
        if self.busy:
            self.messagebox.showinfo("Laboratorio", "Espera a que finalice la tarea local antes de cerrar.")
        else:
            self.root.destroy()


def run(args):
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError as exc:
        raise ValueError(FALLBACK) from exc
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise ValueError(FALLBACK) from exc
    Desktop(root, tk, ttk)
    root.mainloop()
