import asyncio, os, json, random, textwrap, urllib.request, urllib.parse, subprocess, re
import edge_tts
from PIL import Image, ImageDraw, ImageFont
try:
    from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips
except ImportError:
    from moviepy import ImageClip, AudioFileClip, concatenate_videoclips
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

STORE_DOMAIN = "makvetmarket" + ".com"
SCOPES = ["https://" + "www." + "googleapis.com" + "/auth/youtube.upload"]
AMERICAN_VOICES = [
    ("en-US-AvaNeural", "cheerful young American woman in bright modern apartment"),
    ("en-US-AndrewNeural", "enthusiastic friendly American man in stylish modern home"),
    ("en-US-EmmaNeural", "confident relatable American lifestyle creator smiling warmly"),
    ("en-US-BrianNeural", "trustworthy American product reviewer in modern studio")
]
def load_best_font(size):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, size)
            except Exception: pass
    return ImageFont.load_default()
def strip_html(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).strip()
def fetch_store_products():
    api_url = "https://" + STORE_DOMAIN + "/wp-json/wc/store/v1/products?per_page=50"
    try:
        req = urllib.request.Request(api_url, headers={"User-Agent": "MakVetHumanUGC/2.0"})
        items = json.loads(urllib.request.urlopen(req, timeout=25).read().decode("utf-8", errors="ignore"))
        prods = []
        for it in items:
            name = it.get("name", "").strip()
            link = it.get("permalink", "https://" + STORE_DOMAIN)
            desc = strip_html(it.get("short_description") or it.get("description") or name)
            prices = it.get("prices", {})
            minor = int(prices.get("currency_minor_unit", 2))
            raw_p = prices.get("price", "")
            p_str = f"${int(raw_p)/(10**minor):.2f}" if raw_p.isdigit() else ""
            imgs = [im.get("src") for im in it.get("images", []) if im.get("src")]
            if name:
                prods.append({"name": name, "link": link, "desc": desc[:300], "price": p_str, "images": imgs})
        if prods:
            return prods
    except Exception:
        pass
    return [{"name": "MakVet Market Featured Essential", "link": "https://" + STORE_DOMAIN, "desc": "Everyday smart essentials delivered fast.", "price": "Special Deal", "images": []}]

def write_human_ugc_script(product, persona):
    p_name = product["name"]
    p_price = product["price"] or "an amazing price"
    prompt = f"Write a 5-scene American TikTok UGC product review ad spoken by a {persona} for {p_name} ({p_price}). Return ONLY JSON with keys hook_title and scenes (5 objects with narration 18 words and human_scene_prompt 12 words)."
    url = "https://" + "text.pollinations.ai/" + urllib.parse.quote(prompt) + "?json=true"
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "MakVetUGC/2.0"}), timeout=25).read().decode("utf-8", errors="ignore")
        data = json.loads(raw[raw.find("{"):raw.rfind("}")+1])
        if "hook_title" in data and len(data.get("scenes", [])) >= 5:
            return data["hook_title"], [(s["narration"], s["human_scene_prompt"]) for s in data["scenes"][:5]]
    except Exception:
        pass
    return f"I Wish I Found {p_name} Sooner!", [
        (f"Hold on! If you have not seen {p_name} yet, you are seriously missing out on a huge daily upgrade.", f"photorealistic {persona} looking excitedly at camera holding package in bright living room 8k"),
        (f"I used to waste so much time and money on cheap alternatives that broke after just a couple of weeks.", f"photorealistic expressive American shopper looking frustrated at desk natural lighting 8k"),
        (f"Then I ordered {p_name} from MakVet Market, and honestly the build quality blew me away right out of the box.", f"photorealistic smiling {persona} unboxing and inspecting {p_name} happily at table 8k"),
        (f"Right now it is available for {p_price} with fast shipping, and shoppers are grabbing these fast.", f"photorealistic happy American customer using {p_name} with genuine warm smile daylight 8k"),
        (f"Tap the link in my bio or visit makvetmarket dot com right now before this deal sells out!", f"photorealistic {persona} pointing excitedly toward camera smiling in modern home 8k")
    ]
def render_scene(ep, idx, product, h_prompt, caption, out_img):
    W, H = 1080, 1920
    enc = urllib.parse.quote(f"{h_prompt}, candid UGC lifestyle photography, natural skin texture, 8k")
    bg = None
    for att in range(3):
        url = "https://" + f"image.pollinations.ai/prompt/{enc}?width=1080&height=1920&model=flux&nologo=true&seed={ep*100+idx*10+att}"
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": f"MakVet/{att}"}), timeout=30).read()
            if len(data) > 15000:
                t = f"scenes/h_{ep}_{idx}.jpg"
                open(t, "wb").write(data)
                bg = Image.open(t).convert("RGB").resize((W, H))
                break
        except Exception:
            pass
    if bg is None:
        bg = Image.new("RGB", (W, H), (18, 24, 38))
    if product["images"] and idx in (0, 2, 4):
        try:
            pu = product["images"][idx % len(product["images"])]
            pd = urllib.request.urlopen(urllib.request.Request(pu, headers={"User-Agent": "MakVetP/1.0"}), timeout=20).read()
            pt = f"scenes/p_{ep}_{idx}.jpg"
            open(pt, "wb").write(pd)
            th = Image.open(pt).convert("RGB")
            th.thumbnail((320, 320))
            card = Image.new("RGB", (th.width + 20, th.height + 20), (255, 255, 255))
            card.paste(th, (10, 10))
            bg.paste(card, (W - card.width - 55, 240))
        except Exception:
            pass
    img = Image.alpha_composite(bg.convert("RGBA"), Image.new("RGBA", (W, H), (0, 0, 0, 70))).convert("RGB")
    draw = ImageDraw.Draw(img)
    ptag = f" - {product['price']}" if product["price"] else ""
    draw.rounded_rectangle([80, 110, 1000, 195], radius=24, fill=(220, 38, 38))
    draw.text((540, 152), f"MAKVETMARKET.COM{ptag}", fill=(255, 255, 255), font=load_best_font(38), anchor="mm")
    wr = textwrap.fill(caption.upper(), width=23)
    for dx, dy in [(-4,-4),(4,-4),(-4,4),(4,4),(0,5)]:
        draw.multiline_text((540 + dx, H - 450 + dy), wr, fill=(0, 0, 0), font=load_best_font(54), anchor="mm", align="center", spacing=12)
    draw.multiline_text((540, H - 450), wr, fill=(255, 255, 255), font=load_best_font(54), anchor="mm", align="center", spacing=12)
    draw.rounded_rectangle([150, H - 205, 930, H - 125], radius=20, fill=(16, 185, 129))
    draw.text((540, H - 165), "ORDER NOW -> LINK IN BIO", fill=(255, 255, 255), font=load_best_font(38), anchor="mm")
    img.save(out_img, quality=95)

async def main():
    os.makedirs("scenes", exist_ok=True)
    st = json.load(open("store_state.json")) if os.path.exists("store_state.json") else {"ad_counter": 1, "product_index": 0}
    prods = fetch_store_products()
    ad = st["ad_counter"]
    idx = st["product_index"] % len(prods)
    prod = prods[idx]
    voice, persona = AMERICAN_VOICES[ad % len(AMERICAN_VOICES)]
    title, scenes = write_human_ugc_script(prod, persona)
    out_mp4 = f"MakVetMarket_HumanAd_{ad}.mp4"
    clips = []
    for i, (nar, hp) in enumerate(scenes):
        mp3, jpg = f"scenes/v_{ad}_{i}.mp3", f"scenes/f_{ad}_{i}.jpg"
        await edge_tts.Communicate(nar, voice, rate="-3%").save(mp3)
        render_scene(ad, i, prod, hp, nar, jpg)
        au = AudioFileClip(mp3)
        dur = au.duration + 0.45
        bc = ImageClip(jpg)
        bc = bc.with_duration(dur) if hasattr(bc, "with_duration") else bc.set_duration(dur)
        cl = bc.resized(lambda t: 1.0 + 0.13 * (t / max(dur, 0.1))) if hasattr(bc, "resized") else (bc.resize(lambda t: 1.0 + 0.13 * (t / max(dur, 0.1))) if hasattr(bc, "resize") else bc)
        cl = cl.with_audio(au) if hasattr(cl, "with_audio") else cl.set_audio(au)
        clips.append(cl)
    concatenate_videoclips(clips, method="compose").write_videofile(out_mp4, fps=30, codec="libx264", audio_codec="aac", logger=None)
    yt_t = f"{title} | {prod['name'][:40]} #tiktokmademebuyit #shopping #deals #shorts"
    yt_d = f"Get {prod['name']} at MakVet Market:\n{prod['link']}\n\n{prod['desc']}\n#makvetmarket #musthaves #deals #shorts"
    if os.path.exists("token.json"):
        try:
            cr = Credentials.from_authorized_user_file("token.json", SCOPES)
            if cr and cr.expired and cr.refresh_token:
                cr.refresh(Request())
            yt = build("youtube", "v3", credentials=cr)
            req = yt.videos().insert(part="snippet,status", body={"snippet": {"title": yt_t[:95], "description": yt_d, "tags": ["shopping", "deals", "shorts"], "categoryId": "22"}, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}, media_body=MediaFileUpload(out_mp4, chunksize=-1, resumable=True, mimetype="video/mp4"))
            r = None
            while r is None: _, r = req.next_chunk()
            print("YT_STORE_AD_OK:", r["id"])
        except Exception as e:
            print("YT note:", e)
    hk = os.environ.get("STORE_TIKTOK_WEBHOOK_URL", "").strip()
    if hk and os.path.exists(out_mp4):
        try:
            tag = f"ad-{ad}"
            subprocess.run(["gh", "release", "create", tag, out_mp4, "--title", f"Ad {ad}", "--notes", "Store Ad"], check=True)
            up = "https://" + "github." + f"com/MAKVET6991/makvetmarket_auto_ads/releases/download/{tag}/{out_mp4}"
            pl = json.dumps({"title": yt_t, "description": yt_d, "video_url": up, "product_url": prod["link"]}).encode("utf-8")
            print("TIKTOK_STORE_AD_OK:", urllib.request.urlopen(urllib.request.Request(hk, data=pl, headers={"Content-Type": "application/json", "User-Agent": "MakVet/2.0"}), timeout=25).read().decode())
        except Exception as e:
            print("Webhook note:", e)
    if os.path.exists(out_mp4): os.remove(out_mp4)
    st["ad_counter"], st["product_index"] = ad + 1, idx + 1
    json.dump(st, open("store_state.json", "w"))

if __name__ == "__main__":
    asyncio.run(main())
