from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.rbx import ui, uispec, uivariant as v


class Alternatives(unittest.TestCase):
    def setUp(self):
        self.spec = uispec.generate("demo", "Faro", screens=["menu","shop","settings"])
        self.patch = dict(screens=[dict(id="menu",title="Bienvenida",subtitle="¿Qué quieres hacer?",
                                        items=[dict(id="go-settings", text="Ajustes de viaje"),
                                               dict(id="go-shop", text="Mercado")])])

    def test_preserve(self):
        new = v.merge(self.spec,self.patch,"menu","arena")
        self.assertEqual(new["screens"][0]["items"][0]["to"],"settings")
        self.assertEqual(self.spec["screens"][0]["items"][0]["to"],"shop")
        self.assertEqual(new["screens"][1:],self.spec["screens"][1:])
        self.assertEqual(new["theme"],uispec.THEMES["arena"])

    def test_no_commands_or_duplicate(self):
        for changes in (dict(action="buy"),dict(id="go-shop"),dict(text=" ")):
            row = self.patch["screens"][0]["items"][0]
            previous = dict(row)
            row.update(changes)
            with self.assertRaises(ValueError):
                v.merge(self.spec,self.patch,"menu")
            self.patch["screens"][0]["items"][0]=previous

    def test_only_local(self):
        args = SimpleNamespace(id="demo", screen="menu", direction="Faro en la costa", model="local:test")
        with patch.object(ui,"read",return_value=self.spec), patch.object(v.eyes,"_check_model"), \
                patch.object(v.eyes,"_post",return_value=dict(model=args.model, done=True,done_reason="stop",
                             message=dict(role="assistant",content=v.json.dumps(self.patch)))) as post:
            self.assertEqual(v.local(args), self.patch)
            args.model = "a:cloud"
            with self.assertRaises(ValueError):
                v.local(args)
            post.assert_called_once()
