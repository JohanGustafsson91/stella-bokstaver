#!/usr/bin/env python3
"""Genererar ljud med macOS-rösten Alva (Premium) och bygger index.html.

Ljuden cachas i audio/ med en hash av innehållet i filnamnet, så en ändrad
stavning ger automatiskt ett nytt ljud.
"""
import base64
import hashlib
import json
import subprocess
import tempfile
import wave
from pathlib import Path

VOICE = "Alva (Premium)"
RATE = 120
SAMPLE_RATE = 22050
ROOT = Path(__file__).parent
AUDIO_DIR = ROOT / "audio"

# Hur rösten ska läsa ett ord när den vanliga stavningen låter fel.
SPOKEN = {
    "August": "Agust",
}

# (bokstav, vad rösten ska läsa, ord, bild)
LETTERS = [
    ("A", "A.", "apa", "🐒"),
    ("B", "B.", "banan", "🍌"),
    ("C", "C.", "cykel", "🚲"),
    ("D", "D.", "dinosaurie", "🦕"),
    ("E", "E.", "elefant", "🐘"),
    ("F", "F.", "fisk", "🐟"),
    ("G", "G.", "gris", "🐷"),
    ("H", "H.", "hund", "🐶"),
    ("I", "I.", "igelkott", "🦔"),
    ("J", "Ji.", "jordgubbe", "🍓"),
    ("K", "K.", "katt", "🐱"),
    ("L", "L.", "lejon", "🦁"),
    ("M", "M.", "mamma", "👩"),
    ("N", "Enn.", "näsa", "👃"),
    ("O", "O.", "orm", "🐍"),
    ("P", "P.", "pappa", "👨"),
    ("Q", "Q.", None, None),
    ("R", "R.", "räv", "🦊"),
    ("S", "S.", "Stella", "⭐"),
    ("T", "T.", "tåg", "🚂"),
    ("U", "U.", "uggla", "🦉"),
    ("V", "V.", "val", "🐳"),
    ("W", "W.", None, None),
    ("X", "X.", "xylofon", "🎶"),
    ("Y", "Y.", "yxa", "🪓"),
    ("Z", "Z.", "zebra", "🦓"),
    ("Å", "Å.", "åsna", "🫏"),
    ("Ä", "Ä.", "äpple", "🍎"),
    ("Ö", "Ö.", "öra", "👂"),
]

# Ord att skriva i namnspelet: (ord, bild)
WORDS = [
    ("Stella", "⭐"),
    ("August", "💙"),
    ("Tessie", "💜"),
    ("mamma", "👩"),
    ("pappa", "👨"),
    ("farmor", "👵"),
    ("farfar", "👴"),
    ("mormor", "👵"),
    ("morfar", "👴"),
    ("Pontus", "💚"),
    ("David", "💛"),
    ("Fredrik", "🧡"),
    ("Lina", "❤️"),
    ("Ellie", "🩷"),
    ("Axel", "🩵"),
    ("Julius", "🤍"),
    ("Alvar", "💖"),
    ("Tusse", "💗"),
    ("Selma", "💝"),
    ("Nallebjörn", "🧸"),
    ("Bamse", "🐻"),
    ("TV", "📺"),
    ("godis", "🍭"),
    ("tablettask", "🍬"),
]

PRAISE = ["Bra jobbat!", "Hurra!", "Vad duktig du är!"]
NAMES = {w for w, _ in WORDS}
# Klistermärken: (bild, vad rösten säger). Bilden är nyckeln i det som sparats i webbläsaren – byt inte bilder.
STICKERS = [
    ("🐶", "Hund"), ("🐱", "Katt"), ("🐭", "Mus"), ("🐹", "Hamster"), ("🐰", "Kanin"),
    ("🦊", "Räv"), ("🐻", "Björn"), ("🐼", "Panda"), ("🐨", "Koala"), ("🐯", "Tiger"),
    ("🦁", "Lejon"), ("🐮", "Ko"), ("🐷", "Gris"), ("🐸", "Groda"), ("🐵", "Apa"),
    ("🐔", "Höna"), ("🐧", "Pingvin"), ("🐤", "Kyckling"), ("🦄", "Enhörning"), ("🐝", "Bi"),
    ("🦋", "Fjäril"), ("🐞", "Nyckelpiga"), ("🐢", "Sköldpadda"), ("🐙", "Bläckfisk"), ("🦀", "Krabba"),
    ("🐠", "Fisk"), ("🐬", "Delfin"), ("🐳", "Val"), ("🦒", "Giraff"), ("🐘", "Elefant"),
    ("🦓", "Zebra"), ("🦔", "Igelkott"), ("🦕", "Dinosaurie"), ("🦖", "Ti-rex"), ("🌈", "Regnbåge"),
    ("🌸", "Blomma"), ("🍓", "Jordgubbe"), ("🍦", "Glass"), ("🚀", "Raket"), ("🎈", "Ballong"),
]
NUMBERS = ["noll", "ett", "två", "tre", "fyra", "fem", "sex", "sju", "åtta", "nio", "tio",
           "elva", "tolv", "tretton", "fjorton", "femton", "sexton", "sjutton", "arton", "nitton", "tjugo"]
PHRASES = {
    "zero": "Noll. Inga djur alls!",
    "countStart": "Räkna djuren!",
    "howMany": "Hur många är det?",
    "trollAsk": "Vem är det som trippar på min bro? Du får bara gå över om du hittar bokstaven",
    "trollNext": "Vem är det som trippar nu? Hitta bokstaven",
    "trollNo": "Nej! Det där är",
    "tripp": "Tripp, trapp, tripp, trapp!",
    "splash": "Plask! Där åkte trollet i vattnet!",
    "sagaEnd": "Snipp, snapp, snut, så var sagan slut!",
    "trollWins": "Ha ha! Nu får ingen gå över min bro! Vi börjar om!",
    "yum0": "Mums mums! Tack!",
    "yum1": "Mmm, vad gott!",
    "yum2": "Nam nam nam!",
    "sticker": "Du fick ett klistermärke!",
    "memoryStart": "Hitta två som hör ihop!",
    "memoryDone": "Du hittade alla!",
}


def spoken(word: str) -> str:
    return SPOKEN.get(word, word)


def say(text: str) -> tuple:
    return ("say", text)


def name(word: str) -> tuple:
    """Ord läses alltid ensamma och klipps in: mitt i en mening låter de fel."""
    return say(f"{spoken(word)}.")


def pause(seconds: float) -> tuple:
    return ("pause", seconds)


def recipes() -> dict:
    """Varje ljud är en lista av delar. Bokstäver spelas in var för sig och klipps in,
    eftersom rösten uttalar dem annorlunda mitt i en mening."""
    r = {}
    for ch, letter, word, _ in LETTERS:
        r[f"letter:{ch}"] = [say(letter)]
        tail = [] if not word else (
            [pause(0.25), say("som i"), pause(0.1), name(word)] if word in NAMES
            else [pause(0.25), say(f"som i {word}.")])
        r[f"find:{ch}"] = [say("Kan du hitta"), pause(0.25), say(letter)] + tail
        r[f"word:{ch}"] = [say(letter), pause(0.6), say(letter)] + tail
        r[f"hungry:{ch}"] = [say("Jag är hungrig på"), pause(0.25), say(letter)] + tail
        r[f"nope:{ch}"] = [say("Nej tack, det där är"), pause(0.2), say(letter)]
        if word:
            r[f"pic:{ch}"] = [name(word) if word in NAMES else say(f"{word}.")]
    for i, text in enumerate(PRAISE):
        r[f"praise{i}"] = [say(text)]
    r[f"praise{len(PRAISE)}"] = [say("Jättebra!"), pause(0.3), name("Stella")]
    for key, text in PHRASES.items():
        r[key] = [say(text)]
    for pic, text in STICKERS:
        r[f"sticker:{pic}"] = [say(f"{text}!")]
    for n, text in enumerate(NUMBERS):
        r[f"num:{n}"] = [say(f"{text}.")]
    for word, _ in WORDS:
        r[f"say:{word}"] = [name(word)]
        r[f"start:{word}"] = [say("Nu skriver vi"), pause(0.2), name(word)]
        r[f"done:{word}"] = [name(word), pause(0.4), say("Bra jobbat!")]
    return r


def render(parts: list, tmp: Path, cache: dict) -> bytes:
    frames = b""
    for kind, value in parts:
        if kind == "pause":
            frames += b"\x00\x00" * int(value * SAMPLE_RATE)
        elif value not in cache:
            wav = tmp / f"{len(cache)}.wav"
            subprocess.run(["say", "-v", VOICE, "-r", str(RATE),
                            f"--data-format=LEI16@{SAMPLE_RATE}", "-o", str(wav), value], check=True)
            with wave.open(str(wav)) as w:
                cache[value] = w.readframes(w.getnframes())
            frames += cache[value]
        else:
            frames += cache[value]
    return frames


def to_mp3(frames: bytes, out: Path, tmp: Path) -> None:
    wav = tmp / "join.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(frames)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav),
                    "-ac", "1", "-b:a", "48k", str(out)], check=True)


def build_audio() -> dict:
    AUDIO_DIR.mkdir(exist_ok=True)
    audio = {}
    with tempfile.TemporaryDirectory() as t:
        tmp, cache = Path(t), {}
        for key, parts in recipes().items():
            digest = hashlib.sha1(json.dumps([VOICE, RATE, parts]).encode()).hexdigest()[:10]
            mp3 = AUDIO_DIR / f"{digest}.mp3"
            if not mp3.exists():
                print("genererar", key)
                to_mp3(render(parts, tmp, cache), mp3, tmp)
            audio[key] = mp3.read_bytes()
    return audio


def main() -> None:
    audio = build_audio()
    letters = [{"ch": ch, "word": word, "pic": pic} for ch, _, word, pic in LETTERS]
    words = [{"word": w, "pic": pic} for w, pic in WORDS]
    audio_b64 = {k: base64.b64encode(v).decode() for k, v in audio.items()}
    html = (ROOT / "template.html").read_text(encoding="utf-8")
    for marker, value in [("/*LETTERS*/[]", letters), ("/*WORDS*/[]", words), ("/*AUDIO*/{}", audio_b64),
                          ("/*STICKERS*/[]", [pic for pic, _ in STICKERS])]:
        assert marker in html, marker
        html = html.replace(marker, json.dumps(value, ensure_ascii=False))
    out = ROOT / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"{out} ({out.stat().st_size / 1e6:.1f} MB, {len(audio)} ljud)")


if __name__ == "__main__":
    main()
