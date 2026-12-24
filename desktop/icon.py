"""Draw the application mark and export Windows icon sizes at build time."""
from pathlib import Path
from PIL import Image, ImageDraw

out = Path(__file__).parent
im = Image.new('RGBA', (1024, 1024))
d = ImageDraw.Draw(im)
d.rounded_rectangle((28, 28, 996, 996), 230, '#0c1c2b', '#284557', 24)
# A tapered, articulated arm curled around an amber point.
for i, (x, y, a) in enumerate([(365,795,0),(364,690,0),(373,589,12),
                              (407,494,27),(469,411,45),(547,354,64),(640,320,78)]):
    w = 128-i*10
    segment = Image.new('RGBA', (320,320))
    ImageDraw.Draw(segment).rounded_rectangle((160-w,121,160+w,199),35,
                                              (36+14*i,196+8*i,177+7*i))
    im.alpha_composite(segment.rotate(-a, resample=Image.Resampling.BICUBIC), (x-160,y-160))
d.ellipse((687,236,837,386), fill='#ffb45c')
im.resize((256,256),Image.Resampling.LANCZOS).save(out/'icon.png')
im.save(out/'icon.ico', sizes=[(n,n) for n in [16,24,32,48,64,128,256]])
