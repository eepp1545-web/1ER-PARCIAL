"""
Dashboard POO - Gestión de tareas y proyectos

Autor: ERICK ALEJANDRO PÁRRAGA PÁRRAGA
Fecha: 2026-01-31
Descripción:
    Dashboard para organizar proyectos por unidades (UNIDAD 1/2),
    explorar scripts del repositorio (ver/ejecutar),
    y gestionar tareas personales (pendientes/hechas) con persistencia en JSON.

Cómo ejecutar:
    - Consola: python Dashboard.py

Notas:
    - Se añadió un gestor de tareas con guardado local en dashboard_data.json
    - Se mejoró la ejecución multiplataforma sin depender obligatoriamente de xterm
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


# =========================
# Persistencia (JSON)
# =========================
DATA_FILE = Path("dashboard_data.json")


def now_iso() -> str:
    """Retorna fecha/hora actual en ISO (segundos)."""
    return datetime.now().isoformat(timespec="seconds")


def load_data() -> dict:
    """Carga el JSON del dashboard. Si no existe, crea estructura por defecto."""
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return {"saved_at": "", "projects": {}}


def save_data(data: dict) -> None:
    """Guarda la estructura del dashboard en JSON."""
    data["saved_at"] = now_iso()
    DATA_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


# =========================
# Modelo POO: tareas/proyectos
# =========================
@dataclass
class Task:
    """Tarea dentro de un proyecto del dashboard."""
    id: int
    title: str
    description: str = ""
    status: str = "pendiente"  # pendiente | hecha
    priority: str = "media"    # baja | media | alta
    created_at: str = ""
    done_at: str = ""

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = now_iso()

    def mark_done(self) -> None:
        self.status = "hecha"
        self.done_at = now_iso()

    def reopen(self) -> None:
        self.status = "pendiente"
        self.done_at = ""


class TaskManager:
    """
    Gestor de tareas persistente.
    Estructura en JSON:
        projects: {
            "UNIDAD 1 - Taller": {"next_id": 3, "tasks": [ ... ]},
            ...
        }
    """
    def __init__(self) -> None:
        self._data = load_data()
        self._projects: Dict[str, dict] = self._data.get("projects", {})

    def save(self) -> None:
        self._data["projects"] = self._projects
        save_data(self._data)

    def list_projects(self) -> List[str]:
        return sorted(self._projects.keys(), key=lambda x: x.lower())

    def create_project(self, name: str) -> None:
        if name in self._projects:
            raise ValueError("Ya existe un proyecto con ese nombre.")
        self._projects[name] = {"next_id": 1, "tasks": []}
        self.save()

    def delete_project(self, name: str) -> bool:
        if name in self._projects:
            del self._projects[name]
            self.save()
            return True
        return False

    def _get_project(self, name: str) -> dict:
        if name not in self._projects:
            raise ValueError("El proyecto no existe.")
        return self._projects[name]

    def add_task(self, project: str, title: str, description: str, priority: str) -> Task:
        p = self._get_project(project)
        tid = p["next_id"]
        task = Task(id=tid, title=title, description=description, priority=priority)
        p["tasks"].append(asdict(task))
        p["next_id"] = tid + 1
        self.save()
        return task

    def list_tasks(self, project: str, status: Optional[str] = None) -> List[Task]:
        p = self._get_project(project)
        tasks = [Task(**t) for t in p["tasks"]]
        if status:
            tasks = [t for t in tasks if t.status == status]

        priority_order = {"alta": 0, "media": 1, "baja": 2}
        tasks.sort(key=lambda t: (t.status == "hecha", priority_order.get(t.priority, 9), t.id))
        return tasks

    def find_task(self, project: str, task_id: int) -> Optional[Task]:
        p = self._get_project(project)
        for t in p["tasks"]:
            if t["id"] == task_id:
                return Task(**t)
        return None

    def update_task(self, project: str, updated: Task) -> bool:
        p = self._get_project(project)
        for i, t in enumerate(p["tasks"]):
            if t["id"] == updated.id:
                p["tasks"][i] = asdict(updated)
                self.save()
                return True
        return False

    def delete_task(self, project: str, task_id: int) -> bool:
        p = self._get_project(project)
        before = len(p["tasks"])
        p["tasks"] = [t for t in p["tasks"] if t["id"] != task_id]
        if len(p["tasks"]) != before:
            self.save()
            return True
        return False


# =========================
# Exploración del repositorio (tu funcionalidad original)
# =========================
def mostrar_codigo(ruta_script: str) -> Optional[str]:
    """Muestra el contenido de un script .py en consola."""
    ruta_script_absoluta = os.path.abspath(ruta_script)
    try:
        with open(ruta_script_absoluta, "r", encoding="utf-8") as archivo:
            codigo = archivo.read()
            print(f"\n--- Código de {ruta_script} ---\n")
            print(codigo)
            return codigo
    except FileNotFoundError:
        print("El archivo no se encontró.")
        return None
    except Exception as e:
        print(f"Ocurrió un error al leer el archivo: {e}")
        return None


def ejecutar_codigo(ruta_script: str) -> None:
    """
    Ejecuta un script en una nueva ventana si es posible.
    - Windows: cmd /k python script.py
    - Linux/macOS: intenta abrir terminal disponible, si no, ejecuta en la misma terminal.
    """
    try:
        if os.name == "nt":
            subprocess.Popen(["cmd", "/k", "python", ruta_script])
            return

        # Unix: intenta con emuladores comunes
        candidates = [
            ("xterm", ["xterm", "-hold", "-e", "python3", ruta_script]),
            ("gnome-terminal", ["gnome-terminal", "--", "python3", ruta_script]),
            ("konsole", ["konsole", "-e", "python3", ruta_script]),
            ("xfce4-terminal", ["xfce4-terminal", "-e", f"python3 {ruta_script}"]),
        ]

        for exe, cmd in candidates:
            if shutil.which(exe):
                subprocess.Popen(cmd)
                return

        # Fallback: misma terminal
        print("No se encontró un emulador de terminal. Ejecutando en la terminal actual...\n")
        subprocess.run(["python3", ruta_script], check=False)

    except Exception as e:
        print(f"Ocurrió un error al ejecutar el código: {e}")


def mostrar_sub_menu(ruta_unidad: str) -> None:
    sub_carpetas = [f.name for f in os.scandir(ruta_unidad) if f.is_dir()]

    while True:
        print("\nSubmenú - Selecciona una subcarpeta")
        for i, carpeta in enumerate(sub_carpetas, start=1):
            print(f"{i} - {carpeta}")
        print("0 - Regresar al menú principal")

        eleccion_carpeta = input("Elige una subcarpeta o '0' para regresar: ").strip()
        if eleccion_carpeta == "0":
            break

        try:
            idx = int(eleccion_carpeta) - 1
            if 0 <= idx < len(sub_carpetas):
                mostrar_scripts(os.path.join(ruta_unidad, sub_carpetas[idx]))
            else:
                print("Opción no válida. Por favor, intenta de nuevo.")
        except ValueError:
            print("Opción no válida. Por favor, intenta de nuevo.")


def mostrar_scripts(ruta_sub_carpeta: str) -> None:
    scripts = [f.name for f in os.scandir(ruta_sub_carpeta) if f.is_file() and f.name.endswith(".py")]

    while True:
        print("\nScripts - Selecciona un script para ver y ejecutar")
        for i, script in enumerate(scripts, start=1):
            print(f"{i} - {script}")
        print("0 - Regresar al submenú anterior")
        print("9 - Regresar al menú principal")

        eleccion_script = input("Elige un script, '0' para regresar o '9' para ir al menú principal: ").strip()
        if eleccion_script == "0":
            break
        if eleccion_script == "9":
            return

        try:
            idx = int(eleccion_script) - 1
            if 0 <= idx < len(scripts):
                ruta_script = os.path.join(ruta_sub_carpeta, scripts[idx])
                codigo = mostrar_codigo(ruta_script)
                if codigo:
                    ejecutar = input("¿Desea ejecutar el script? (1: Sí, 0: No): ").strip()
                    if ejecutar == "1":
                        ejecutar_codigo(ruta_script)
                    elif ejecutar == "0":
                        print("No se ejecutó el script.")
                    else:
                        print("Opción no válida. Regresando al menú de scripts.")
                    input("\nPresiona Enter para volver al menú de scripts.")
            else:
                print("Opción no válida. Por favor, intenta de nuevo.")
        except ValueError:
            print("Opción no válida. Por favor, intenta de nuevo.")


# =========================
# UI: Menú de tareas (nuevo)
# =========================
def choose_priority() -> str:
    mapping = {"1": "alta", "2": "media", "3": "baja"}
    while True:
        print("Prioridad: 1) alta  2) media  3) baja")
        op = input("Elige (1-3): ").strip()
        if op in mapping:
            return mapping[op]
        print("Opción inválida.")


def input_non_empty(prompt: str) -> str:
    while True:
        s = input(prompt).strip()
        if s:
            return s
        print("No puede estar vacío.")


def menu_tareas() -> None:
    """
    Menú del gestor de tareas personal.
    Permite crear proyectos, agregar tareas, marcar completadas y guardar en JSON.
    """
    tm = TaskManager()

    while True:
        print("\n==============================")
        print("   GESTOR DE TAREAS (POO)     ")
        print("==============================")
        print("1) Ver proyectos")
        print("2) Crear proyecto")
        print("3) Eliminar proyecto")
        print("4) Entrar a un proyecto")
        print("0) Volver al menú principal")

        op = input("Elige una opción: ").strip()

        if op == "1":
            projects = tm.list_projects()
            if not projects:
                print("No hay proyectos aún.")
            else:
                print("\n=== PROYECTOS ===")
                for p in projects:
                    pending = len(tm.list_tasks(p, status="pendiente"))
                    done = len(tm.list_tasks(p, status="hecha"))
                    print(f"- {p} (pendientes: {pending}, hechas: {done})")

        elif op == "2":
            name = input_non_empty("Nombre del proyecto (ej: UNIDAD 1 - Taller 2): ")
            try:
                tm.create_project(name)
                print("Proyecto creado ✅")
            except ValueError as e:
                print(f"{e}")

        elif op == "3":
            name = input_non_empty("Nombre exacto del proyecto a eliminar: ")
            if tm.delete_project(name):
                print("Proyecto eliminado 🗑️")
            else:
                print("No existe ese proyecto.")

        elif op == "4":
            project = input_non_empty("Nombre exacto del proyecto: ")
            if project not in tm.list_projects():
                print("No existe ese proyecto.")
                continue

            while True:
                print(f"\n--- Proyecto: {project} ---")
                print("1) Ver tareas (todas)")
                print("2) Ver pendientes")
                print("3) Ver hechas")
                print("4) Agregar tarea")
                print("5) Marcar tarea como hecha")
                print("6) Reabrir tarea")
                print("7) Editar tarea")
                print("8) Eliminar tarea")
                print("0) Volver")

                sop = input("Elige una opción: ").strip()

                if sop == "1":
                    tasks = tm.list_tasks(project)
                elif sop == "2":
                    tasks = tm.list_tasks(project, status="pendiente")
                elif sop == "3":
                    tasks = tm.list_tasks(project, status="hecha")
                else:
                    tasks = []

                if sop in {"1", "2", "3"}:
                    if not tasks:
                        print("No hay tareas para mostrar.")
                    else:
                        for t in tasks:
                            icon = "✅" if t.status == "hecha" else "🕒"
                            print(f"{icon} #{t.id} [{t.priority}] {t.title}")
                            if t.description:
                                print(f"    - {t.description}")

                elif sop == "4":
                    title = input_non_empty("Título: ")
                    desc = input("Descripción: ").strip()
                    pr = choose_priority()
                    t = tm.add_task(project, title, desc, pr)
                    print(f"Tarea creada ✅ (ID: {t.id})")

                elif sop == "5":
                    tid = int(input_non_empty("ID de tarea: "))
                    t = tm.find_task(project, tid)
                    if not t:
                        print("No existe ese ID.")
                    else:
                        t.mark_done()
                        tm.update_task(project, t)
                        print("Tarea marcada como hecha ✅")

                elif sop == "6":
                    tid = int(input_non_empty("ID de tarea: "))
                    t = tm.find_task(project, tid)
                    if not t:
                        print("No existe ese ID.")
                    else:
                        t.reopen()
                        tm.update_task(project, t)
                        print("Tarea reabierta ↩️")

                elif sop == "7":
                    tid = int(input_non_empty("ID de tarea: "))
                    t = tm.find_task(project, tid)
                    if not t:
                        print("No existe ese ID.")
                        continue
                    new_title = input(f"Nuevo título (enter para mantener: {t.title}): ").strip()
                    new_desc = input("Nueva descripción (enter para mantener): ").strip()
                    change_pr = input("¿Cambiar prioridad? (s/n): ").strip().lower() == "s"
                    if new_title:
                        t.title = new_title
                    if new_desc:
                        t.description = new_desc
                    if change_pr:
                        t.priority = choose_priority()
                    tm.update_task(project, t)
                    print("Tarea actualizada ✏️")

                elif sop == "8":
                    tid = int(input_non_empty("ID de tarea: "))
                    if tm.delete_task(project, tid):
                        print("Tarea eliminada 🗑️")
                    else:
                        print("No existe ese ID.")

                elif sop == "0":
                    break

                else:
                    print("Opción inválida.")

        elif op == "0":
            break
        else:
            print("Opción inválida.")


# =========================
# Menú principal
# =========================
def mostrar_menu() -> None:
    # Ruta base del proyecto (donde está Dashboard.py)
    ruta_base = os.path.dirname(__file__)

    # NOTA: tu repo usa carpetas "UNIDAD 1" / "UNIDAD 2".
    # En tu código original estabas usando "Unidad 1" / "Unidad 2" (diferente mayúscula).
    # Para evitar fallos, ajustamos al nombre real recomendado.
    unidades = {
        "1": "UNIDAD 1",
        "2": "UNIDAD 2",
    }

    while True:
        print("\nMenu Principal - Dashboard")
        print("1 - UNIDAD 1 (explorar scripts)")
        print("2 - UNIDAD 2 (explorar scripts)")
        print("3 - Gestor de tareas (personal)")
        print("0 - Salir")

        eleccion = input("Elige una opción: ").strip()

        if eleccion == "0":
            print("Saliendo del programa.")
            break

        elif eleccion in {"1", "2"}:
            ruta_unidad = os.path.join(ruta_base, unidades[eleccion])
            if not os.path.isdir(ruta_unidad):
                print(f"⚠️  No se encontró la carpeta: {unidades[eleccion]}")
                print("Revisa el nombre exacto de las carpetas en el proyecto.")
                continue
            mostrar_sub_menu(ruta_unidad)

        elif eleccion == "3":
            menu_tareas()

        else:
            print("Opción no válida. Por favor, intenta de nuevo.")


# Ejecutar el dashboard
if __name__ == "__main__":
    mostrar_menu()
