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
    output_path = os.path.join(parent_dir, prefix + base_name)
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
    page.scroll = ft.ScrollMode.AUTO
    page.padding = 20

    selected_apk_path: dict[str, str | None] = {"path": None}

    selected_file_text = ft.Text("لم يتم اختيار ملف APK بعد", size=13)
    permission_status_text = ft.Text("حالة إذن التخزين: بانتظار التحقق", size=12)
    report_box = ft.Container(
        content=ft.Text("ستظهر نتائج التحليل أو التقليل هنا.", size=13),
        padding=12,
        border=ft.border.all(1, ft.Colors.OUTLINE),
        border_radius=8,
    )

    def set_report(lines: list[str]):
        report_box.content = ft.Column(
            [ft.Text(line, size=13, selectable=True) for line in lines],
            spacing=4,
        )
        page.update()

    def on_file_picked(e: ft.FilePickerResultEvent):
        if e.files and len(e.files) > 0:
            path = e.files[0].path
            if path:
                selected_apk_path["path"] = path
                selected_file_text.value = f"الملف المختار: {path}"
                page.update()

    file_picker = ft.FilePicker(on_result=on_file_picked)
    page.overlay.append(file_picker)

    def request_storage_and_choose(_):
        # على أندرويد نطلب إذن التخزين أولاً إن أمكن، ثم نفتح منتقي الملفات
        if page.platform == ft.PagePlatform.ANDROID:
            try:
                # دعم واجهات الصلاحيات حسب إصدار Flet
                if hasattr(page, "request_permission"):
                    page.request_permission("storage")
                permission_status_text.value = "تم طلب إذن الوصول إلى مساحة التخزين."
            except Exception as ex:
                permission_status_text.value = f"تنبيه الصلاحيات: {ex}"
        else:
            permission_status_text.value = "الوصول إلى الملفات متاح على النظام الحالي."

        page.update()
        file_picker.pick_files(
            dialog_title="Choose APK File",
            allowed_extensions=["apk"],
            allow_multiple=False,
        )

    def handle_analyze(_):
        apk = selected_apk_path["path"]
        if not apk or not os.path.exists(apk):
            set_report(["⚠️ يرجى الضغط على Choose واختيار ملف APK أولاً."])
            return
        info = analyze_apk(apk)
        set_report([
            "📊 APK Analysis",
            f"File : {info['file']}",
            f"Path : {info['path']}",
            f"Size : {info['size_mb']} MB",
        ])

    def handle_reduce(mode: str):
        apk = selected_apk_path["path"]
        if not apk or not os.path.exists(apk):
            set_report(["⚠️ يرجى الضغط على Choose واختيار ملف APK أولاً."])
            return
        try:
            res = run_reduce(apk, mode=mode)
            set_report([
                f"✅ {'Smart Reduce' if mode == 'smart' else 'Ultra Reduce'} Report",
                f"Original Size : {res['original_mb']} MB",
                f"New Size      : {res['new_mb']} MB",
                f"Reduced       : {res['saved_mb']} MB",
                f"Files Removed : {res['files_removed']}",
                f"Arch Removed  : {res['arch_removed']}",
                f"Output        : {res['output_path']}",
            ])
        except Exception as ex:
            set_report([f"❌ حدث خطأ أثناء المعالجة: {ex}"])

    header = ft.Column(
        [
            ft.Text("reducer", size=24, weight=ft.FontWeight.BOLD),
            ft.Divider(thickness=1),
        ],
        spacing=6,
    )

    controls_row = ft.Row(
        [
            ft.ElevatedButton(
                text="Choose",
                icon=ft.Icons.FOLDER_OPEN,
                on_click=request_storage_and_choose,
            ),
            ft.OutlinedButton(
                text="Analyze",
                on_click=handle_analyze,
            ),
            ft.FilledButton(
                text="Smart Reduce",
                on_click=lambda _: handle_reduce("smart"),
            ),
            ft.FilledTonalButton(
                text="Ultra Reduce",
                on_click=lambda _: handle_reduce("ultra"),
            ),
        ],
        wrap=True,
        spacing=10,
        run_spacing=10,
    )

    page.add(
        header,
        permission_status_text,
        controls_row,
        selected_file_text,
        report_box,
    )


if __name__ == "__main__":
    ft.app(target=main)
