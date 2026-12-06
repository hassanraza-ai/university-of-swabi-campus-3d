"""Run with: python3 -m unittest discover -s tests."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from render_finals import render_finals


class RenderFinalsTests(unittest.TestCase):
    def setUp(self):
        self.project = Mock()
        self.marker = Mock()
        self.preview = Mock()
        self.project.__truediv__ = Mock(
            side_effect={".render_done2": self.marker, "previews": self.preview}.__getitem__
        )
        self.preview.__truediv__ = Mock(side_effect=lambda name: f"previews/{name}")
        self.scene = SimpleNamespace(
            cycles=SimpleNamespace(), render=SimpleNamespace(image_settings=SimpleNamespace()),
            view_settings=SimpleNamespace(),
        )
        self.hero = SimpleNamespace(type="CAMERA")
        self.wide = SimpleNamespace(type="CAMERA")
        self.cameras = {"Hero": self.hero, "Wide": self.wide}
        self.calls = []
        self.render = Mock(side_effect=self.record_render)
        self.bpy = SimpleNamespace(
            data=SimpleNamespace(objects=self.cameras),
            context=SimpleNamespace(scene=self.scene),
            ops=SimpleNamespace(render=SimpleNamespace(render=self.render)),
        )

    def record_render(self, write_still):
        self.assertTrue(write_still)
        self.marker.write_text.assert_not_called()
        self.calls.append((self.scene.camera, self.scene.render.filepath))

    def test_creates_preview_directory_and_marks_only_after_both_renders(self):
        render_finals(self.bpy, self.project)

        self.preview.mkdir.assert_called_once_with(parents=True, exist_ok=True)
        self.assertEqual(self.calls, [(self.hero, "previews/hero_final.png"),
                                     (self.wide, "previews/wide_final.png")])
        self.marker.unlink.assert_called_once_with(missing_ok=True)
        self.marker.write_text.assert_called_once_with("finals done\n", encoding="utf-8")

    def test_rejects_missing_or_invalid_cameras_without_rendering(self):
        del self.cameras["Wide"]
        self.cameras["Hero"].type = "MESH"

        with self.assertRaisesRegex(RuntimeError, "Hero, Wide"):
            render_finals(self.bpy, self.project)

        self.marker.unlink.assert_called_once_with(missing_ok=True)
        self.render.assert_not_called()
        self.marker.write_text.assert_not_called()

    def test_does_not_mark_a_failed_render_as_done(self):
        self.render.side_effect = RuntimeError("render failed")

        with self.assertRaisesRegex(RuntimeError, "render failed"):
            render_finals(self.bpy, self.project)

        self.marker.unlink.assert_called_once_with(missing_ok=True)
        self.marker.write_text.assert_not_called()
