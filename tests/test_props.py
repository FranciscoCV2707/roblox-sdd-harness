import unittest
from tools.rbx import props
class Props(unittest.TestCase):
    def test_model(self):
        asset='<roblox version="4"><Item class="Model"><Item class="MeshPart"><Properties><Content name="MeshId"><url>rbxassetid://150</url></Content></Properties></Item></Item></roblox>'
        self.assertIn("rbxassetid://150",props.inventory(asset.encode(),"obj"))
        for changed in (asset.replace("MeshPart","Script"),asset.replace("rbxassetid","https"),"<!DOCTYPE foo>"+asset,asset[:-1]):
            with self.assertRaises(ValueError):
                props.inventory(changed.encode(),"obj")
