"""GIF karşılaştırmasını penceresiz Motion JPEG AVI olarak kaydet."""
import argparse
from io import BytesIO
from pathlib import Path
from struct import pack

from PIL import Image, ImageSequence


def chunk(tag,data):
    return tag+pack("<I",len(data))+data+(b"\0" if len(data)%2 else b"")


def list_chunk(kind,data):
    return chunk(b"LIST",kind+data)


def encode(source,destination):
    with Image.open(source) as gif:
        width,height=gif.size
        milliseconds=gif.info["duration"]
        frames=[]
        for frame in ImageSequence.Iterator(gif):
            if frame.info["duration"]!=milliseconds:
                raise ValueError("Constant frame interval is required")
            output=BytesIO()
            frame.convert("RGB").save(output,format="JPEG",quality=88)
            frames.append(output.getvalue())
    rate=1000
    count=len(frames)
    max_size=max(map(len,frames))
    avi=pack("<14I",milliseconds*1000,max_size*rate//milliseconds,0,0x10,count,0,1,
             max_size,width,height,0,0,0,0)
    stream=pack("<4s4sIHH8I4h",b"vids",b"MJPG",0,0,0,0,milliseconds,rate,0,
                count,max_size,0xffffffff,0,0,0,width,height)
    format_data=pack("<IiiHH4sIiiII",40,width,height,1,24,b"MJPG",width*height*3,0,0,0,0)
    header=list_chunk(b"hdrl",chunk(b"avih",avi)+list_chunk(b"strl",chunk(b"strh",stream)
                      +chunk(b"strf",format_data)))
    movie=[]
    index=[]
    offset=4
    for frame in frames:
        data=chunk(b"00dc",frame)
        index.append(pack("<4sIII",b"00dc",0x10,offset,len(frame)))
        movie.append(data)
        offset+=len(data)
    destination.write_bytes(b"RIFF"+pack("<I",4+len(header)+12+sum(map(len,movie))+8+16*count)
        +b"AVI "+header+list_chunk(b"movi",b"".join(movie))+chunk(b"idx1",b"".join(index)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("gif",type=Path,nargs="+")
    for src in p.parse_args().gif:
        encode(src,src.with_suffix(".avi"))


if __name__=="__main__":
    main()
