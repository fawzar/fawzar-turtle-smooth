import sys
from PIL import Image,ImageDraw,ImageFont
font,out=sys.argv[1],sys.argv[2]; size=int(sys.argv[3]) if len(sys.argv)>3 else 64
lines=sys.argv[4:] or ["ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz","0123456789 !?¡¿.,:;…-–— ‘’“”‚„ ‹›«»","()[]{}/\\|_ @#$%&*+−=<>×÷^~ ¢£€¥§¶©®™°ªº•·",
 "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞẞŒŁĦ","àáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿßœłħđ","ĄĆČĎĘĚĞĢĶĹĻĽŃŅŇŐŘŚŞŠȘȚŤŮŰŲŹŻŽ","ąćčďęěğģķĺļľńņňőřśşšșțťůűųźżž ˆˇ˘˙˚˛˜˝¨¯´¸`",
 "The quick brown fox jumps over the lazy dog.","Hamburgefonstiv HHOHHOOH nnonnoon 1234567890"]
f=ImageFont.truetype(font,size)
lh=int(size*1.45);img=Image.new("RGB",(max(int(f.getlength(t))+60 for t in lines),lh*len(lines)+30),'white');d=ImageDraw.Draw(img)
for i,t in enumerate(lines): d.text((20,15+i*lh),t,font=f,fill='black')
img.save(out)
