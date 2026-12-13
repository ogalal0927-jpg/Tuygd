import asyncio
import os
import shutil
import zipfile
import flet as ft


def analyze_apk(apk_path: str) -> dict:
    size_mb = os.path.getsize(apk_path) / (1024 * 1024)
    return {
        "file": os.path.basename(apk_path),
        "path": apk_path,
        "size_mb": round(size_mb, 2),
    }


def extract_apk(apk_path: str, folder: str) -> None:
    with zipfile.ZipFile(apk_path, "r") as zip_ref:
        zip_ref.extractall(folder)


def rebuild_apk(folder: str, output_path: str) -> None:
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for root, _, files in os.walk(folder):
            for file in files:
                full_path = os.path.join(root, file)
                arcname = os.path.relpath(full_path, folder)
                zipf.write(full_path, arcname)


def clean_basic(folder: str) -> int:
    remove_ext = {".txt", ".md", ".bak", ".log"}
    removed = 0
    for root, _, files in os.walk(folder):
        for f in files:
            if os.path.splitext(f)[1].lower() in remove_ext:
                os.remove(os.path.join(root, f))
                removed += 1
    return removed


def remove_arch(folder: str, mode: str = "ultra") -> int:
    lib_path = os.path.join(folder, "lib")
    removed = 0
    target_archs = {"x86", "x86_64"} if mode == "ultra" else {"x86"}
    if os.path.exists(lib_path):
        for arch in os.listdir(lib_path):
            arch_dir = os.path.join(lib_path, arch)
            if arch in target_archs and os.path.isdir(arch_dir):
                shutil.rmtree(arch_dir)
                removed += 1
    return removed


def run_reduce(apk_path: str, mode: str = "ultra") -> dict:
    parent_dir = os.path.dirname(apk_path) or "."
    base_name = os.path.basename(apk_path)
    prefix = "smart_reduced_" if mode == "smart" else "ultra_reduced_"
    output_filename = prefix + base_name

    downloads_dir = "/storage/emulated/0/Download"
    if os.path.isdir(downloads_dir) and os.access(downloads_dir, os.W_OK):
        output_path = os.path.join(downloads_dir, output_filename)
    else:
        output_path = os.path.join(parent_dir, output_filename)

    temp_dir = os.path.join(parent_dir, "apk_temp_work")

    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir, ignore_errors=True)

    original_mb = os.path.getsize(apk_path) / (1024 * 1024)
    extract_apk(apk_path, temp_dir)
    files_removed = clean_basic(temp_dir)
    arch_removed = remove_arch(temp_dir, mode=mode)
    rebuild_apk(temp_dir, output_path)
    shutil.rmtree(temp_dir, ignore_errors=True)

    new_mb = os.path.getsize(output_path) / (1024 * 1024)
    return {
        "original_mb": round(original_mb, 2),
        "new_mb": round(new_mb, 2),
        "saved_mb": round(max(0.0, original_mb - new_mb), 2),
        "files_removed": files_removed,
        "arch_removed": arch_removed,
        "output_path": output_path,
    }


def main(page: ft.Page):
    page.title = "reducer"
    page.theme_mode = ft.ThemeMode.DARK
    page.scroll = ft.ScrollMode.AUTO
    page.padding = 16

    path_input = ft.TextField(
        label="APK File Path",
        hint_text="اختر ملف APK أو اكتب مساره هنا",
        expand=True,
        border_radius=10,
    )

    mode_dropdown = ft.Dropdown(
        label="Mode",
        value="ultra",
        width=160,
        options=[
            ft.dropdown.Option("smart", "Smart Reduce"),
            ft.dropdown.Option("ultra", "Ultra Reduce"),
        ],
    )

    permission_text = ft.Text("Storage Permission: Ready", size=12)
    status_text = ft.Text("", size=12)

    report_text = ft.Text(
        "ستظهر نتائج التحليل أو التنفيذ هنا.",
        size=13,
        selectable=True,
    )

    report_box = ft.Container(
        content=report_text,
        padding=12,
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        border_radius=10,
    )

    def set_report(lines: list[str]):
        report_text.value = "\n".join(lines)
        page.update()

    async def on_choose_click(_):
        if page.platform == ft.PagePlatform.ANDROID:
            try:
                if hasattr(page, "request_permission"):
                    res = page.request_permission("storage")
                    if asyncio.iscoroutine(res):
                        await res
                permission_text.value = "Storage Permission: Requested"
            except Exception as ex:
                permission_text.value = f"Storage Permission Notice: {ex}"
        else:
            permission_text.value = "Storage Permission: Available"

        page.update()

        try:
            picker = ft.FilePicker()
            files = await picker.pick_files(
                dialog_title="Choose APK File",
                allowed_extensions=["apk"],
                allow_multiple=False,
            )
            if files and len(files) > 0 and files[0].path:
                path_input.value = files[0].path
                status_text.value = "تم اختيار الملف بنجاح."
                page.update()
        except Exception as ex:
            status_text.value = f"تعذر فتح منتقي الملفات: {ex}"
            page.update()

    def on_analyze_click(_):
        apk = (path_input.value or "").strip()
        if not apk or not os.path.exists(apk):
            set_report(["⚠️ يرجى اختيار ملف APK صحيح أولاً."])
            return
        info = analyze_apk(apk)
        set_report([
            "📊 APK Analysis",
            f"File : {info['file']}",
            f"Path : {info['path']}",
            f"Size : {info['size_mb']} MB",
        ])

    async def on_start_click(_):
        apk = (path_input.value or "").strip()
        if not apk or not os.path.exists(apk):
            set_report(["⚠️ يرجى اختيار ملف APK صحيح أولاً."])
            return

        selected_mode = mode_dropdown.value or "ultra"
        status_text.value = "⏳ جاري التنفيذ..."
        page.update()

        try:
            res = await asyncio.to_thread(run_reduce, apk, selected_mode)
            status_text.value = "✅ اكتملت العملية."
            set_report([
                f"✅ {'Smart Reduce' if selected_mode == 'smart' else 'Ultra Reduce'} Report",
                f"Original Size : {res['original_mb']} MB",
                f"New Size      : {res['new_mb']} MB",
                f"Reduced       : {res['saved_mb']} MB",
                f"Files Removed : {res['files_removed']}",
                f"Arch Removed  : {res['arch_removed']}",
                f"Output        : {res['output_path']}",
            ])
        except Exception as ex:
            status_text.value = "❌ فشل التنفيذ."
            set_report([f"❌ خطأ أثناء المعالجة: {ex}"])
        finally:
            page.update()

    header = ft.Column(
        [
            ft.Text("reducer", size=24, weight=ft.FontWeight.BOLD),
            ft.Divider(thickness=1),
        ],
        spacing=6,
    )

    picker_row = ft.Row(
        [
            path_input,
            ft.Button(
                content=ft.Text("Choose"),
                icon=ft.Icons.FOLDER_OPEN,
                on_click=on_choose_click,
            ),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=10,
    )

    action_row = ft.Row(
        [
            mode_dropdown,
            ft.Button(
                content=ft.Text("Analyze"),
                icon=ft.Icons.ANALYTICS_OUTLINED,
                on_click=on_analyze_click,
            ),
            ft.Button(
                content=ft.Text("Start"),
                icon=ft.Icons.PLAY_ARROW,
                on_click=on_start_click,
            ),
        ],
        wrap=True,
        spacing=10,
        run_spacing=10,
    )

    page.add(
        header,
        permission_text,
        picker_row,
        action_row,
        status_text,
        report_box,
    )


if __name__ == "__main__":
    ft.run(main)
