from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserIconView
from kivy.uix.boxlayout import BoxLayout
from kivy.properties import StringProperty
from threading import Thread
from pathlib import Path
import traceback

from apk_modifier.engine import ApkModifier, ToolError

KV = r"""
#:import dp kivy.metrics.dp
BoxLayout:
    orientation: "vertical"
    padding: dp(14)
    spacing: dp(10)

    canvas.before:
        Color:
            rgba: 0.94, 0.96, 0.98, 1
        Rectangle:
            pos: self.pos
            size: self.size

    BoxLayout:
        size_hint_y: None
        height: dp(54)
        Label:
            text: "APK Modifier"
            color: 0.08, 0.15, 0.25, 1
            bold: True
            font_size: "23sp"
            halign: "right"
            valign: "middle"
            text_size: self.size

    Label:
        text: "تغيير اسم وأيقونة التطبيق مع إعادة بناء وتوقيع APK"
        size_hint_y: None
        height: dp(42)
        color: 0.22, 0.29, 0.38, 1
        halign: "right"
        valign: "middle"
        text_size: self.size

    ScrollView:
        do_scroll_x: False
        GridLayout:
            cols: 1
            spacing: dp(10)
            size_hint_y: None
            height: self.minimum_height

            Label:
                text: "ملف APK الأصلي"
                size_hint_y: None
                height: dp(26)
                color: 0.08, 0.15, 0.25, 1
                halign: "right"
                text_size: self.size

            BoxLayout:
                size_hint_y: None
                height: dp(48)
                TextInput:
                    id: apk_path
                    hint_text: "اختر ملف APK"
                    multiline: False
                    font_size: "14sp"
                Button:
                    text: "اختيار"
                    size_hint_x: None
                    width: dp(92)
                    on_release: app.choose_file("apk")

            Label:
                text: "الاسم الجديد (اختياري)"
                size_hint_y: None
                height: dp(26)
                color: 0.08, 0.15, 0.25, 1
                halign: "right"
                text_size: self.size

            TextInput:
                id: app_name
                hint_text: "مثال: تطبيقي"
                multiline: False
                size_hint_y: None
                height: dp(48)
                font_size: "16sp"

            Label:
                text: "أيقونة PNG جديدة (اختياري)"
                size_hint_y: None
                height: dp(26)
                color: 0.08, 0.15, 0.25, 1
                halign: "right"
                text_size: self.size

            BoxLayout:
                size_hint_y: None
                height: dp(48)
                TextInput:
                    id: icon_path
                    hint_text: "اختر صورة PNG مربعة"
                    multiline: False
                    font_size: "14sp"
                Button:
                    text: "اختيار"
                    size_hint_x: None
                    width: dp(92)
                    on_release: app.choose_file("icon")

            Label:
                text: "مجلد الحفظ"
                size_hint_y: None
                height: dp(26)
                color: 0.08, 0.15, 0.25, 1
                halign: "right"
                text_size: self.size

            BoxLayout:
                size_hint_y: None
                height: dp(48)
                TextInput:
                    id: output_dir
                    text: str(app.default_output)
                    multiline: False
                    font_size: "14sp"
                Button:
                    text: "مجلد"
                    size_hint_x: None
                    width: dp(92)
                    on_release: app.choose_folder()

            Button:
                text: "بدء التعديل"
                size_hint_y: None
                height: dp(52)
                background_normal: ""
                background_color: 0.10, 0.39, 0.72, 1
                on_release: app.start_modify()

            Label:
                id: status
                text: "جاهز. اختر ملف APK للبدء."
                size_hint_y: None
                height: dp(90)
                color: 0.10, 0.18, 0.28, 1
                halign: "right"
                valign: "top"
                text_size: self.size
"""

class ApkModifierApp(App):
    default_output = StringProperty(str(Path.home() / "APK_Modifier_Output"))

    def build(self):
        self.title = "APK Modifier"
        Path(self.default_output).mkdir(parents=True, exist_ok=True)
        return Builder.load_string(KV)

    def choose_file(self, kind):
        chooser = FileChooserIconView(path="/storage/emulated/0", filters=["*.apk"] if kind == "apk" else ["*.png"])
        layout = BoxLayout(orientation="vertical", spacing=8)
        layout.add_widget(chooser)
        from kivy.uix.button import Button
        buttons = BoxLayout(size_hint_y=None, height="48dp", spacing=8)
        popup = Popup(title="اختر الملف", content=layout, size_hint=(0.95, 0.9))
        def select(*_):
            if chooser.selection:
                self.root.ids.apk_path.text = chooser.selection[0] if kind == "apk" else self.root.ids.apk_path.text
                if kind == "icon":
                    self.root.ids.icon_path.text = chooser.selection[0]
                popup.dismiss()
        buttons.add_widget(Button(text="اختيار", on_release=select))
        buttons.add_widget(Button(text="إلغاء", on_release=popup.dismiss))
        layout.add_widget(buttons)
        popup.open()

    def choose_folder(self):
        chooser = FileChooserIconView(path="/storage/emulated/0", dirselect=True)
        layout = BoxLayout(orientation="vertical", spacing=8)
        layout.add_widget(chooser)
        from kivy.uix.button import Button
        buttons = BoxLayout(size_hint_y=None, height="48dp", spacing=8)
        popup = Popup(title="اختر مجلد الحفظ", content=layout, size_hint=(0.95, 0.9))
        def select(*_):
            if chooser.selection:
                self.root.ids.output_dir.text = chooser.selection[0]
                popup.dismiss()
        buttons.add_widget(Button(text="اختيار", on_release=select))
        buttons.add_widget(Button(text="إلغاء", on_release=popup.dismiss))
        layout.add_widget(buttons)
        popup.open()

    def start_modify(self):
        apk = self.root.ids.apk_path.text.strip()
        name = self.root.ids.app_name.text.strip() or None
        icon = self.root.ids.icon_path.text.strip() or None
        outdir = self.root.ids.output_dir.text.strip()
        if not apk:
            self.set_status("يرجى اختيار ملف APK أولاً.")
            return
        self.set_status("جارٍ فحص الأدوات والملفات...")
        Thread(target=self._worker, args=(apk, name, icon, outdir), daemon=True).start()

    def _worker(self, apk, name, icon, outdir):
        try:
            modifier = ApkModifier()
            result = modifier.modify(apk_path=apk, new_name=name, icon_path=icon, output_dir=outdir)
            Clock.schedule_once(lambda dt: self.set_status("اكتمل التعديل بنجاح:\n" + str(result)))
        except Exception as exc:
            message = f"تعذر إكمال العملية:\n{exc}"
            Clock.schedule_once(lambda dt, m=message: self.set_status(m))

    def set_status(self, value):
        self.root.ids.status.text = value

if __name__ == "__main__":
    ApkModifierApp().run()
