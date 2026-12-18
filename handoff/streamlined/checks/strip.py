import sys
from PIL import Image
ims=[Image.open(p).convert('RGB') for p in sys.argv[2:]]
w=Image.new('RGB',(sum(i.width for i in ims),max(i.height for i in ims)),'white');x=0
for i in ims: w.paste(i,(x,0));x+=i.width
w.save(sys.argv[1])
