"""Entry point do WhisperBox."""

from pathlib import Path
import webview
from src.ui.api import WhisperBoxAPI


def main():
    api = WhisperBoxAPI()

    window = webview.create_window(
        "WhisperBox",
        url=str(Path(__file__).parent / "src" / "ui" / "index.html"),
        js_api=api,
        width=900,
        height=680,
        min_size=(700, 560),
        background_color="#0f0f0f",
    )

    # Injeta referência à janela na API para poder disparar eventos JS
    api._window = window

    webview.start(debug=False)


if __name__ == "__main__":
    main()
