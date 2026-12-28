from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ANDROID_NS = "http://schemas.android.com/apk/res/android"
ET.register_namespace("android", ANDROID_NS)

class ToolError(RuntimeError):
    pass

def find_tool(name):
    path = shutil.which(name)
    if path:
        return path
    raise ToolError(
        f"الأداة {name} غير موجودة في PATH. ثبّت apktool و apksigner ثم أعد المحاولة."
    )

def run_command(args, cwd=None):
    proc = subprocess.run(
        [str(x) for x in args],
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace"
    )
    if proc.returncode != 0:
        tail = (proc.stdout or "")[-3500:]
        raise ToolError(f"فشل الأمر: {' '.join(map(str, args))}\n{tail}")
    return proc.stdout or ""

class ApkModifier:
    """Decode, edit label/icon resources, rebuild and sign an APK."""

    def __init__(self):
        self.apktool = find_tool("apktool")
        self.apksigner = find_tool("apksigner")

    def modify(self, apk_path, new_name=None, icon_path=None, output_dir=None):
        apk = Path(apk_path).expanduser().resolve()
        if not apk.is_file() or apk.suffix.lower() != ".apk":
            raise ToolError("مسار APK غير صحيح.")
        if icon_path:
            icon = Path(icon_path).expanduser().resolve()
            if not icon.is_file() or icon.suffix.lower() != ".png":
                raise ToolError("الأيقونة يجب أن تكون صورة PNG.")
        else:
            icon = None

        outdir = Path(output_dir or apk.parent).expanduser().resolve()
        outdir.mkdir(parents=True, exist_ok=True)
        output_apk = outdir / f"{apk.stem}_modified_signed.apk"

        with tempfile.TemporaryDirectory(prefix="apk_modifier_") as tmp:
            work = Path(tmp)
            decoded = work / "decoded"
            unsigned = work / "rebuilt.apk"
            keystore = work / "debug.keystore"

            run_command([self.apktool, "d", "-f", str(apk), "-o", str(decoded)])

            if new_name:
                self._change_app_name(decoded, new_name)
            if icon:
                self._replace_icons(decoded, icon)

            run_command([self.apktool, "b", str(decoded), "-o", str(unsigned)])
            self._ensure_debug_keystore(keystore)
            run_command([
                self.apksigner, "sign",
                "--ks", str(keystore),
                "--ks-pass", "pass:android",
                "--key-pass", "pass:android",
                "--out", str(output_apk),
                str(unsigned)
            ])
            run_command([self.apksigner, "verify", "--verbose", str(output_apk)])

        return output_apk

    def _change_app_name(self, decoded, new_name):
        strings_files = list((decoded / "res").glob("values*/strings.xml"))
        changed = False
        for file in strings_files:
            try:
                tree = ET.parse(file)
                root = tree.getroot()
                for item in root.findall("string"):
                    if item.get("name") == "app_name":
                        item.text = new_name
                        tree.write(file, encoding="utf-8", xml_declaration=True)
                        changed = True
            except ET.ParseError:
                continue

        if not changed:
            manifest = decoded / "AndroidManifest.xml"
            tree = ET.parse(manifest)
            root = tree.getroot()
            app = root.find("application")
            if app is None:
                raise ToolError("لم يتم العثور على عنصر application في Manifest.")
            app.set(f"{{{ANDROID_NS}}}label", new_name)
            tree.write(manifest, encoding="utf-8", xml_declaration=True)

    def _replace_icons(self, decoded, icon):
        candidates = []
        for folder in (decoded / "res").glob("*"):
            if folder.is_dir() and (folder.name.startswith("mipmap") or folder.name.startswith("drawable")):
                for file in folder.iterdir():
                    low = file.name.lower()
                    if file.is_file() and file.suffix.lower() == ".png" and (
                        "ic_launcher" in low or "app_icon" in low or "launcher" in low
                    ):
                        candidates.append(file)
        if not candidates:
            raise ToolError(
                "لم أعثر على ملفات أيقونة PNG بأسماء شائعة مثل ic_launcher. "
                "قد يستخدم التطبيق أيقونة adaptive أو اسماً مخصصاً؛ لم يتم تغيير الأيقونة."
            )
        for target in candidates:
            shutil.copy2(icon, target)

    def _ensure_debug_keystore(self, keystore):
        keytool = shutil.which("keytool")
        if not keytool:
            raise ToolError("الأداة keytool غير موجودة. ثبّت Java JDK.")
        run_command([
            keytool, "-genkeypair", "-v",
            "-keystore", str(keystore),
            "-storepass", "android",
            "-alias", "androiddebugkey",
            "-keypass", "android",
            "-keyalg", "RSA",
            "-keysize", "2048",
            "-validity", "10000",
            "-dname", "CN=Android Debug,O=Android,C=US"
        ])
