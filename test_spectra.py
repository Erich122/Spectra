import time
import unittest
import tkinter as tk
from sensors import busy, decode_cpu
from spectra import Monitor


class Tests(unittest.TestCase):
    def test_cpu(self):
        self.assertIsNone(busy(None, (1, 2)))
        self.assertIsNone(busy((2, 4), (2, 4)))
        self.assertEqual(busy((1, 4), (26, 104)), 75)

    def test_temperature(self):
        self.assertEqual(decode_cpu("54.2"), (54.2, ""))
        for value in ("NO_DRIVER", "NEED_ADMIN", "NO_SENSOR", "nan", "-1", "200", ""):
            temp, hint = decode_cpu(value)
            self.assertIsNone(temp)
            self.assertTrue(hint)

    def test_monitor(self):
        root = tk.Tk()
        root.attributes("-alpha", 0)
        app = Monitor(root)
        try:
            root.update()
            time.sleep(1.1)
            root.update()
            print(app.sensors.cpu, app.sensors.gpu.name, app.history[-1], app.registered)
            for i in (0, 2):
                self.assertTrue(0 <= app.history[-1][i] <= 100)
            for _ in range(65):
                app.history.append(app.history[-1])
            app.draw()
            self.assertEqual(len(app.history), 60)
            for width in (540, 810):
                app.toggle()
                root.update()
                self.assertEqual(root.winfo_width(), width)
                for item in app.canvas.find_all():
                    if app.canvas.type(item) == "text":
                        bounds = app.canvas.bbox(item)
                        self.assertLessEqual(bounds[2], width)
                        self.assertLessEqual(bounds[3], root.winfo_height())
        finally:
            app.close()


if __name__ == "__main__":
    unittest.main()
