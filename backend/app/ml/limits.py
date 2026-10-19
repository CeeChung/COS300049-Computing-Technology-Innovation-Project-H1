# cost caps checked before expensive work (DoS defence, layer 1)

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Limits:
    max_text_chars: int = 20_000
    pdf_max_pages: int = 20
    ocr_max_pages: int = 5
    image_max_pixels: int = 12_000_000
    docx_max_unzipped: int = 10_000_000
    docx_max_ratio: int = 100


LIMITS = Limits()


class InputLimitError(ValueError):
    # args stay (code, message) so the error survives pickling back from a worker process
    def __init__(self, code: str, message: str):
        super().__init__(code, message)

    @property
    def code(self) -> str:
        return self.args[0]

    @property
    def message(self) -> str:
        return self.args[1]


class UnreadableInput(ValueError):
    pass
