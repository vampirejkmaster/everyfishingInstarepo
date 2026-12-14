# publish.py — 폴더 안의 사진(1~10장)과 caption.txt를 인스타에 올립니다
import os, sys, glob, json, random, time, urllib.parse, requests

API = "https://graph.facebook.com/v21.0"
USER = os.environ["IG_USER_ID"]
TOKEN = os.environ["IG_ACCESS_TOKEN"]
BASE = os.environ["IMG_BASE"].rstrip("/")
folder = sys.argv[1].strip("/")


def call(path, **data):
    data["access_token"] = TOKEN
    r = requests.post(f"{API}/{path}", data=data, timeout=60).json()
    if "error" in r:
        e = r["error"]
        sys.exit(f"오류(#{e.get('code')}): {e.get('message')}")
    return r["id"]


if os.path.exists(f"{folder}/posted.txt"):
    sys.exit(f"{folder}는 이미 올린 폴더예요. 다시 올리려면 posted.txt를 지우세요")

photos = sorted(p for p in glob.glob(f"{folder}/*") if p.lower().endswith((".jpg", ".jpeg")))[:10]
if not photos:
    sys.exit(f"{folder} 폴더에 JPG 사진이 없어요")
cap_file = f"{folder}/caption.txt"
caption = open(cap_file, encoding="utf-8").read() if os.path.exists(cap_file) else ""
urls = [BASE + "/" + urllib.parse.quote(p.replace("\\", "/")) for p in photos]

if len(urls) == 1:
    box = call(f"{USER}/media", image_url=urls[0], caption=caption)
else:
    kids = [call(f"{USER}/media", image_url=u, is_carousel_item="true") for u in urls]
    box = call(f"{USER}/media", media_type="CAROUSEL", children=",".join(kids), caption=caption)

# 인스타가 사진을 다 받아 갈 때까지 기다립니다
for _ in range(20):
    state = requests.get(f"{API}/{box}", params={"fields": "status_code", "access_token": TOKEN}, timeout=30).json()
    if state.get("status_code") in ("FINISHED", "ERROR"):
        break
    time.sleep(3)

post_id = call(f"{USER}/media_publish", creation_id=box)
open(f"{folder}/posted.txt", "w").write(post_id)  # 두 번 올라가지 않게 표시
print("게시 완료! 게시물 번호:", post_id)


# 릴스: reel.mp4가 있으면 날씨에 어울리는 음악을 무작위로 붙여 따로 게시 (2026-12-15 추가)
# 음악은 Meta가 외부 앱에 허락한 곡만 나옴(Instagram Audio API, v22.0). 사진 게시물엔 음악을 붙일 수 없음
reel = f"{folder}/reel.mp4"
if os.path.exists(reel) and not os.path.exists(f"{folder}/reel_posted.txt"):
    try:
        API = "https://graph.facebook.com/v22.0"
        words = ["rain", "rainy day"] if caption.count("🌧") >= 2 else ["ocean", "calm", "sea", "chill acoustic", "peaceful"]
        word = random.choice(words)
        songs = requests.get(f"{API}/ig_audio", params={"audio_type": "music", "user_id": USER, "search_query": word,
                                                     "access_token": TOKEN}, timeout=30).json().get("audio", [])
        songs = [a for a in songs if (a.get("duration_in_ms") or 0) >= 30000] or songs
        song = random.choice(songs) if songs else None
        extra = {"audio_configuration": json.dumps({"audio_id": song["audio_id"]})} if song else {}
        print("릴스 음악:", f"{song['title']} - {song.get('display_artist')} (검색어 {word})" if song else "못 찾아서 음악 없이")
        rbox = call(f"{USER}/media", media_type="REELS", video_url=BASE + "/" + urllib.parse.quote(reel),
                    caption=caption, share_to_feed="true", **extra)
        for _ in range(60):  # 영상은 처리에 1~3분 걸림
            state = requests.get(f"{API}/{rbox}", params={"fields": "status_code", "access_token": TOKEN}, timeout=30).json()
            if state.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
                break
            time.sleep(5)
        reel_id = call(f"{USER}/media_publish", creation_id=rbox)
        open(f"{folder}/reel_posted.txt", "w").write(reel_id)
        print("릴스 게시 완료! 게시물 번호:", reel_id)
    except (SystemExit, Exception) as e:  # 릴스가 실패해도 사진 게시 표시(posted.txt)는 저장되게 함
        print("릴스 오류(사진 게시물은 올라감):", e)
