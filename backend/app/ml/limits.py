# cost caps checked before expensive work (DoS defence, layer 1)

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Limits:
    # undefended baseline: no caps, same as assignment 2
    max_text_chars: int = 10**12
    pdf_max_pages: int = 10**12
    ocr_max_pages: int = 10**12
    image_max_pixels: int = 10**12
    docx_max_unzipped: int = 10**12
    docx_max_ratio: int = 10**12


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
