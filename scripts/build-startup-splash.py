"""Compose the supplied Etherneco logo for DRM scanout and the X11 backdrop."""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent.parent
out = root / 'build/bootmenu'
out.mkdir(parents=True, exist_ok=True)
logo = Image.open(root / 'assets/etherneco-logo-header.png').convert('RGBA')
logo.thumbnail((1052, 528), Image.Resampling.LANCZOS)
screen = Image.new('RGB', (1440, 3120), 'black')
screen.paste(logo, ((1440-logo.width)//2, 1164-logo.height//2), logo)
screen.save(out / 'splash.png')
(out / 'splash.xrgb').write_bytes(screen.tobytes('raw', 'BGRX'))
font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 42)
small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 28)
with (out / 'startup-frames.xrgb').open('wb') as animation:
    for frame in range(24):
        tile = Image.new('RGB', (1000, 260), 'black')
        draw = ImageDraw.Draw(tile)
        draw.text((500, 38), 'Uruchamianie EtherPocket', font=font, anchor='mm', fill='#e5f4ff')
        draw.text((500, 96), 'Twoja przestrzeń. W Twojej kieszeni.', font=small, anchor='mm', fill='#7794aa')
        for dot in range(5):
            pulse = (1 + math.cos(frame/24*2*math.pi-dot*.8))/2
            color = (int(25+10*pulse), int(60+140*pulse), int(90+155*pulse))
            x = 404+dot*48
            draw.ellipse((x-7, 175-7*pulse, x+7, 189-7*pulse), fill=color)
        animation.write(tile.tobytes('raw', 'BGRX'))
        if frame == 0:
            screen.paste(tile, (220, 1470))
screen.save(out / 'splash.png')
(out / 'splash.xrgb').write_bytes(screen.tobytes('raw', 'BGRX'))
