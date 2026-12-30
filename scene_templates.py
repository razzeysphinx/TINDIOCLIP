"""Original editable, static HTML scenes using the HyperFrames root contract.
No third-party code, external assets, script execution, or rendering service.
"""
from dataclasses import dataclass, asdict
from html import escape
from pathlib import Path
import json
import math
import re

@dataclass(frozen=True)
class TitleScene:
    title: str
    subtitle: str = ''
    background: str = '#101827'
    foreground: str = '#ffffff'
    accent: str = '#69d5c5'
    duration: float = 4
    width: int = 1920
    height: int = 1080

    def validate(self):
        for value, limit in ((self.title, 80), (self.subtitle, 160)):
            if not isinstance(value, str) or len(value) > limit or any(ord(c)<32 for c in value):
                raise ValueError('Invalid scene text')
        if not self.title.strip():
            raise ValueError('Title is required')
        for color in (self.background, self.foreground, self.accent):
            if not isinstance(color, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
                raise ValueError('Use six-digit hex colors')
        if type(self.duration) not in (int,float) or not math.isfinite(self.duration) or not 0.5<=self.duration<=60:
            raise ValueError('Duration must be 0.5–60 seconds')
        if (self.width,self.height) not in ((1920,1080),(1080,1920),(1280,720),(640,360)):
            raise ValueError('Unsupported dimensions')

    def html(self):
        self.validate()
        return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Original title scene</title>
<style>html,body{{margin:0}}#root{{position:relative;width:{self.width}px;height:{self.height}px;background:{self.background};color:{self.foreground};font-family:Arial,sans-serif;overflow:hidden;display:flex;align-items:center;justify-content:center}}article{{width:80%;overflow-wrap:anywhere}}h1{{font-size:{int(self.width*.06)}px;margin:0 0 24px}}p{{font-size:{int(self.width*.03)}px;line-height:1.35}}.accent{{width:90px;height:8px;background:{self.accent};margin-bottom:40px}}</style></head>
<body><main id="root" data-composition-id="main" data-start="0" data-duration="{self.duration}" data-width="{self.width}" data-height="{self.height}" data-no-timeline="true"><article><div class="accent"></div><h1>{escape(self.title)}</h1><p>{escape(self.subtitle)}</p></article></main></body></html>'''

    def export(self, directory):
        """Write editable parameters and HTML to a new directory only."""
        html = self.html()
        target = Path(directory)
        target.mkdir(parents=False, exist_ok=False)
        (target/'scene.json').write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding='utf-8')
        (target/'index.html').write_text(html, encoding='utf-8')
        return target
