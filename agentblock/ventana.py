# SPDX-License-Identifier: Apache-2.0
"""La ventana: un switch. Todo lo demás vive en el servicio."""
import json, socket, sys, threading
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk
from . import SOCKET

CSS = b"""
switch.grande { min-width: 168px; border-radius: 99px; padding: 6px; }
switch.grande > slider { min-width: 72px; min-height: 72px; border-radius: 99px; }
switch.grande:checked { background-color: @success_bg_color; }
switch.grande > image { color: transparent; }
"""
CUBRE = "Frena a los agentes de terminal y servidores MCP que reconoce, y mete en jaula a launchers como Steam o Lutris. No cubre la nube ni apps como Claude Desktop o Cursor."


def ask(cmd, timeout=5):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(timeout); s.connect(SOCKET)
        s.sendall(json.dumps({"cmd": cmd}).encode() + b"\n")
        return json.loads(s.makefile().readline())


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="AgentBlock", default_width=380, default_height=430, resizable=False)
        self.busy = False
        self.switch = Gtk.Switch(halign=Gtk.Align.CENTER, tooltip_text="Bloquear agentes"); self.switch.add_css_class("grande")
        self.switch.update_property([Gtk.AccessibleProperty.LABEL], ["Bloquear agentes"])
        self.handler = self.switch.connect("state-set", self.flip)
        self.title = Gtk.Label(); self.title.add_css_class("title-1")
        self.text = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=32)
        foot = Gtk.Label(label=CUBRE, wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=44, vexpand=True, valign=Gtk.Align.END)
        foot.add_css_class("caption"); foot.add_css_class("dim-label")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=36, margin_bottom=24, margin_start=28, margin_end=28)
        for w in (self.switch, self.title, self.text, foot):
            box.append(w)
        self.title.set_margin_top(12)
        view = Adw.ToolbarView(content=box); view.add_top_bar(Adw.HeaderBar()); self.set_content(view)
        self.refresh(); GLib.timeout_add_seconds(2, self.refresh)

    def show_state(self, on, note=None, aviso=None):
        with self.switch.handler_block(self.handler):
            self.switch.set_active(on); self.switch.set_state(on)
        self.switch.set_sensitive(True)
        self.title.set_label("Prendido" if on else "Apagado")
        self.text.set_label(note or ("Los agentes pueden platicar, pero no tocar nada." if on else "Los agentes pueden actuar como siempre.") + (f"\n{aviso}" if aviso else ""))

    def refresh(self):
        if not self.busy:
            try:
                r = ask("estado"); self.show_state(r["prendido"], aviso=r.get("aviso"))
            except (OSError, ValueError, KeyError):
                self.switch.set_sensitive(False); self.title.set_label("Sin protección")
                self.text.set_label("El servicio de AgentBlock no está corriendo.")
        return True

    def flip(self, _switch, want):
        if self.busy:  # ya hay una petición en camino: se ignora sin perder el ratón
            GLib.idle_add(lambda: self.hold(not want))
            return True
        self.busy = True
        self.title.set_label("Prendiendo…" if want else "¿Apagar?")
        self.text.set_label("Probando que de verdad frene." if want else "Escribe tu contraseña en la ventana del sistema.")

        def work():
            try:
                r = ask("prender" if want else "apagar", 200)
            except (OSError, ValueError):
                r = {"ok": False, "error": "el servicio no contestó"}
            GLib.idle_add(self.done, want, r)
        threading.Thread(target=work, daemon=True).start()
        return True

    def hold(self, active):
        with self.switch.handler_block(self.handler):
            self.switch.set_active(active)
        return False

    def done(self, want, r):
        on = r["prendido"] if "prendido" in r else not want
        note = None if r["ok"] else ("No se prendió: " + r["error"] if want else "Sigue prendido: no se confirmó la contraseña." if r["error"] == "cancelado" else r["error"])
        self.show_state(on, note)
        GLib.timeout_add_seconds(0 if r["ok"] else 5, self.free)

    def free(self):
        self.busy = False
        return False


def main():
    app = Adw.Application(application_id="agentblock.Ventana")

    def go(app):
        p = Gtk.CssProvider(); p.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        (app.get_active_window() or Window(app)).present()
    app.connect("activate", go)
    return app.run(sys.argv[:1])


if __name__ == "__main__":
    sys.exit(main())
