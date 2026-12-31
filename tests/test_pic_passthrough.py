import importlib.machinery
import importlib.util
import io
import pathlib
import unittest
from unittest import mock

from PIL import Image

source = pathlib.Path(__file__).resolve().parents[1] / "ask-jeebs.pyw"
loader = importlib.machinery.SourceFileLoader("askjeebs", str(source))
spec = importlib.util.spec_from_loader(loader.name, loader)
app = importlib.util.module_from_spec(spec)
loader.exec_module(app)

class PicPassthroughTests(unittest.TestCase):
    def test_encoding(self):
        self.assertEqual(app.pollinations_pic("A ginger cat wearing medieval armour"),
            "https://image.pollinations.ai/prompt/A%20ginger%20cat%20wearing%20medieval%20armour")
        self.assertEqual(app.pollinations_pic("雪 & a/b? # café"),
            "https://image.pollinations.ai/prompt/%E9%9B%AA%20%26%20a%2Fb%3F%20%23%20caf%C3%A9")
    def test_empty(self):
        with self.assertRaisesRegex(ValueError, "Enter an image prompt"):
            app.pollinations_pic("  \t ")

    def test_fetch_validates_decodes_and_resizes_in_worker_path(self):
        source = io.BytesIO()
        Image.new("RGB", (900, 450), "red").save(source, format="PNG")

        class Response:
            headers = {"Content-Type": "image/png"}
            def __init__(self, data): self.data = io.BytesIO(data)
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, size): return self.data.read(size)

        stop = app.CancelJob()
        with mock.patch.object(app, "request", return_value=Response(source.getvalue())) as request:
            image = app.fetch_pic("https://image.test/prompt", stop)
        request.assert_called_once_with("https://image.test/prompt", headers={"Accept":"image/*"}, timeout=120)
        self.assertEqual(image.size, (440, 220))
        self.assertEqual(image.mode, "RGB")

    def test_rejects_non_image_response(self):
        class Response:
            headers = {"Content-Type": "text/html"}
            def __enter__(self): return self
            def __exit__(self, *args): pass
        with mock.patch.object(app, "request", return_value=Response()):
            with self.assertRaisesRegex(ValueError, "did not return an image"):
                app.fetch_pic("https://image.test/prompt", app.CancelJob())

    def test_inline_render_dispatch_keeps_fallback_url(self):
        class Output:
            def __init__(self): self.calls=[]
            def configure(self, **kwargs): self.calls.append(("configure",kwargs))
            def image_create(self, *args, **kwargs): self.calls.append(("image",args,kwargs))
            def insert(self, *args, **kwargs): self.calls.append(("insert",args,kwargs))
            def see(self, *args): self.calls.append(("see",args))
        class AppHarness:
            show_pic=app.App.show_pic
            set_output=lambda self, text, formatted=False: setattr(self, "fallback", (text, formatted))
            schedule_fit=lambda self: None
        instance=AppHarness();instance.root=object();instance.output=Output();instance.inline_images=[]
        image=Image.new("RGB",(3,2))
        with mock.patch("PIL.ImageTk.PhotoImage", return_value="photo"):
            instance.show_pic("https://image.test/generated",image)
        self.assertEqual(instance.fallback,("[Open original image](https://image.test/generated)",True))
        self.assertIn(("image",("answer_start",),{"image":"photo"}),instance.output.calls)
        self.assertEqual(instance.inline_images,["photo"])

if __name__ == "__main__":
    unittest.main()
