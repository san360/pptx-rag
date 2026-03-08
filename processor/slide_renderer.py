import subprocess
import tempfile
from pathlib import Path

from pdf2image import convert_from_path


class SlideRenderer:
    def render(self, pptx_path: Path, slide_numbers: list[int], output_dir: Path) -> dict[int, str]:
        output_dir.mkdir(parents=True, exist_ok=True)
        if not slide_numbers:
            return {}

        with tempfile.TemporaryDirectory() as temp_dir_name:
            temp_dir = Path(temp_dir_name)
            try:
                subprocess.run(
                    [
                        "soffice",
                        "--headless",
                        "--convert-to",
                        "pdf",
                        "--outdir",
                        str(temp_dir),
                        str(pptx_path),
                    ],
                    check=True,
                    capture_output=True,
                )
            except (FileNotFoundError, subprocess.CalledProcessError):
                return {}

            pdf_path = temp_dir / f"{pptx_path.stem}.pdf"
            if not pdf_path.exists():
                return {}

            asset_map: dict[int, str] = {}
            for slide_number in slide_numbers:
                images = convert_from_path(
                    pdf_path,
                    dpi=180,
                    first_page=slide_number,
                    last_page=slide_number,
                )
                if not images:
                    continue

                target = output_dir / f"{pptx_path.stem}-slide-{slide_number}.png"
                images[0].save(target, format="PNG")
                asset_map[slide_number] = str(target)

            return asset_map
