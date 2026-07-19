import requests
from datetime import datetime, timedelta
import xml.etree.ElementTree as ET
import urllib.parse
import re  
import threading
import time

try:
    import yt_dlp
    import vlc
    VLC_AVAILABLE = True
except ImportError:
    VLC_AVAILABLE = False

current_player = None
current_news_articles = []
current_news_index = 0

def robust_get(url, headers=None, timeout=5, retries=3):
    for attempt in range(retries):
        try:
            return requests.get(url, headers=headers, timeout=timeout)
        except requests.exceptions.RequestException as e:
            if attempt == retries - 1:
                raise e
            print(f"[Network] Connection glitch. Retrying ({attempt+1}/{retries})...")
            time.sleep(1)

def _get_current_location():
    try:
        loc_resp = robust_get("http://ip-api.com/json/", timeout=5).json()
        lat = loc_resp.get("lat")
        lon = loc_resp.get("lon")
        city = loc_resp.get("city", "your city")
        return lat, lon, city
    except Exception:
        return None, None, None

def get_current_location_string():
    print("[Skills] Fetching auto-location...")
    lat, lon, city = _get_current_location()
    if city and city != "your city":
        return f"We are currently located in {city}."
    return "I am having trouble figuring out our exact location right now."

def get_weather():
    print(f"[Skills] Fetching raw weather data matrix for LLM processing...")
    try:
        lat, lon, city = _get_current_location()
        if not lat or not lon: return "Location unknown."
        
        weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true&hourly=temperature_2m,precipitation_probability,weathercode&daily=temperature_2m_max,temperature_2m_min,weathercode&timezone=auto"
        weather_resp = robust_get(weather_url, timeout=5).json()
        
        conditions = {
            0: "clear skies", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
            45: "foggy", 48: "rime fog", 51: "light drizzle", 53: "moderate drizzle", 55: "heavy drizzle",
            61: "light rain", 63: "moderate rain", 65: "heavy rain",
            71: "light snow", 73: "snowing", 75: "heavy snow",
            80: "light rain showers", 81: "moderate rain showers", 82: "violent rain showers",
            95: "thunderstorms"
        }
        
        current = weather_resp.get("current_weather", {})
        c_temp = current.get("temperature")
        c_cond = conditions.get(current.get("weathercode", 0), "variable")
        
        now_iso = datetime.now().strftime("%Y-%m-%dT%H:00")
        times = weather_resp["hourly"]["time"]
        try:
            start_idx = times.index(now_iso)
        except ValueError:
            start_idx = 0
            
        hourly_forecast = []
        for i in range(start_idx+1, min(start_idx+13, len(times)), 2): 
            t_hour = times[i].split("T")[1]
            temp = weather_resp["hourly"]["temperature_2m"][i]
            precip = weather_resp["hourly"]["precipitation_probability"][i]
            cond = conditions.get(weather_resp["hourly"]["weathercode"][i], "variable")
            hourly_forecast.append(f"{t_hour}: {temp}°C, {cond}, {precip}% rain chance")
            
        t_max = weather_resp["daily"]["temperature_2m_max"][1]
        t_min = weather_resp["daily"]["temperature_2m_min"][1]
        t_cond = conditions.get(weather_resp["daily"]["weathercode"][1], "variable")
        
        raw_data_string = f"City: {city}. Current: {c_temp}°C, {c_cond}. Next 12 hours: {'; '.join(hourly_forecast)}. Tomorrow: {t_min}°C to {t_max}°C, {t_cond}."
        return raw_data_string
        
    except Exception as e:
        print(f"[Skills Warning] Weather fetch failed: {e}")
        return "Weather API unavailable."

def get_time():
    print("[Skills] Fetching local time...")
    now = datetime.now()
    time_str = now.strftime("%I:%M %p").lstrip('0')
    date_str = now.strftime("%A, %B %d")
    return f"It is currently {time_str} on {date_str}."

def get_distance(destination):
    print(f"[Skills] Parsing driving distance to raw query: '{destination}'...")
    try:
        lat1, lon1, city = _get_current_location()
        if not lat1 or not lon1: return "I don't know where we are right now."

        clean_dest = destination.lower()
        fluff_phrases = [
            "how far is", "where is", "the nearest", "nearest", 
            "closest", "a nearby", "nearby", "directions to", 
            "distance to", "how long to drive to", "get to", "the"
        ]
        for phrase in fluff_phrases:
            clean_dest = clean_dest.replace(phrase, "").strip()
            
        if not clean_dest: return "No destination caught."

        search_query = clean_dest
        if city.lower() not in clean_dest:
            search_query = f"{clean_dest} near {city}"

        safe_query = urllib.parse.quote(search_query)
        headers = {'User-Agent': 'AIPet_Desktop_Assistant/1.0'}
        geo_url = f"https://nominatim.openstreetmap.org/search?q={safe_query}&format=json&limit=1"
        geo_resp = robust_get(geo_url, headers=headers, timeout=5).json()

        if not geo_resp: 
            geo_url_fallback = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(clean_dest)}&format=json&limit=1"
            geo_resp = robust_get(geo_url_fallback, headers=headers, timeout=5).json()

        if not geo_resp: return f"Couldn't map {clean_dest}."
            
        lat2, lon2 = float(geo_resp[0]["lat"]), float(geo_resp[0]["lon"])
        dest_name = geo_resp[0].get("display_name", clean_dest).split(',')[0]

        route_url = f"http://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=false"
        route_resp = robust_get(route_url, timeout=5).json()
        if route_resp.get("code") != "Ok": return f"Route failed to {dest_name}."

        distance_meters = route_resp["routes"][0]["distance"]
        duration_seconds = route_resp["routes"][0]["duration"]
        distance_km = round(distance_meters / 1000, 1)
        duration_mins = round(duration_seconds / 60)
        
        hours, mins = duration_mins // 60, duration_mins % 60
        time_str = f"{hours} hours and {mins} minutes" if hours > 0 else f"{mins} minutes"
        
        now = datetime.now()
        eta = now + timedelta(seconds=duration_seconds)
        eta_str = eta.strftime("%I:%M %p").lstrip('0')

        return f"Destination: {dest_name}. Distance: {distance_km} km. Drive time: {time_str}. ETA if left now: {eta_str}."
    except Exception as e:
        return "Map servers unavailable."

def search_news(query):
    global current_news_articles, current_news_index
    print(f"[Skills] Searching specific news for: {query}")
    try:
        safe_query = urllib.parse.quote(query)
        url = f"https://news.google.com/rss/search?q={safe_query}"
        resp = robust_get(url, timeout=5)
        root = ET.fromstring(resp.content)
        
        current_news_articles = []
        for item in root.findall('.//item')[:10]:
            title = item.find('title').text
            clean_title = title.rsplit(' - ', 1)[0]
            source = title.rsplit(' - ', 1)[-1] if ' - ' in title else "the news"
            current_news_articles.append({"title": clean_title, "source": source})
            
        current_news_index = 0
        if not current_news_articles: return f"No news found about {query}."
        return f"Source: {current_news_articles[0]['source']}. Headline: {current_news_articles[0]['title']}."
    except Exception as e:
        return "News search failed."

def next_news_article():
    global current_news_articles, current_news_index
    if not current_news_articles: return "No loaded news."
    current_news_index += 1
    if current_news_index >= len(current_news_articles):
        current_news_index = 0
        return "End of news list."
    article = current_news_articles[current_news_index]
    return f"Source: {article['source']}. Headline: {article['title']}."

def get_news():
    print("[Skills] Fetching latest global news...")
    try:
        url = "https://news.google.com/rss"
        resp = robust_get(url, timeout=5)
        root = ET.fromstring(resp.content)
        headlines = []
        for item in root.findall('.//item')[:4]:
            title = item.find('title').text
            headlines.append(title.rsplit(' - ', 1)[0])
        if not headlines: return "No headlines."
        return f"Top Headlines: 1. {headlines[0]}. 2. {headlines[1]}. 3. {headlines[2]}. 4. {headlines[3]}."
    except Exception as e:
        return "News fetch failed."

def play_music(query):
    global current_player
    if not VLC_AVAILABLE: return "I need the yt-dlp and python-vlc packages installed to play music."
    print(f"[Skills] Searching YouTube for: {query}")
    try:
        if current_player is not None: current_player.stop()
        ydl_opts = {'format': 'bestaudio/best', 'noplaylist': True, 'quiet': True, 'default_search': 'ytsearch1'}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch:{query}", download=False)
            if 'entries' in info and len(info['entries']) > 0: info = info['entries'][0]
            else: return f"I couldn't find anything for {query}."
            audio_url, title = info['url'], info['title']

        instance = vlc.Instance('--no-video')
        current_player = instance.media_player_new()
        media = instance.media_new(audio_url)
        current_player.set_media(media)
        current_player.play()
        return f"Playing {title}."
    except Exception as e:
        print(f"[Skills Warning] YouTube playback failed: {e}")
        return "I had trouble playing that song from YouTube."

def stop_music():
    global current_player
    if current_player is not None:
        current_player.stop()
        current_player = None 
        return True
    return False

def is_music_playing():
    global current_player
    try:
        if current_player is not None:
            return current_player.is_playing() == 1
    except Exception:
        pass
    return False

def start_reminder(user_query, callback):
    print(f"[Skills] Parsing reminder from: '{user_query}'")
    text = user_query.lower()
    
    total_seconds = 0
    sec_match = re.search(r'(\d+)\s*(sec|second)', text)
    min_match = re.search(r'(\d+)\s*(min|minute)', text)
    hr_match = re.search(r'(\d+)\s*(hr|hour)', text)
    
    if sec_match: total_seconds += int(sec_match.group(1))
    if min_match: total_seconds += int(min_match.group(1)) * 60
    if hr_match: total_seconds += int(hr_match.group(1)) * 3600
    
    if total_seconds == 0: total_seconds = 60 
        
    task = text
    task = re.sub(r'remind me', '', task, flags=re.IGNORECASE)
    task = re.sub(r'set a timer', '', task, flags=re.IGNORECASE)
    task = re.sub(r'in \d+\s*(sec|second|min|minute|hr|hour)s?', '', task, flags=re.IGNORECASE)
    task = task.strip()
    
    if task.startswith('to '): task = task[3:]
    elif task.startswith('about '): task = task[6:]
    elif task.startswith('for '): task = task[4:]
        
    if not task: task = "your timer"

    def _alarm():
        print(f"\n[Skills] Reminder Triggered: {task}")
        callback(task)
        
    timer = threading.Timer(total_seconds, _alarm)
    timer.daemon = True
    timer.start()
    
    mins = total_seconds // 60
    secs = total_seconds % 60
    time_str = ""
    if mins > 0: time_str += f"{mins} minute" + ("s" if mins > 1 else "")
    if secs > 0: time_str += (f" and " if time_str else "") + f"{secs} second" + ("s" if secs > 1 else "")
    if not time_str: time_str = f"{total_seconds} seconds"
    
    return f"Alright, I've set a reminder to {task} for {time_str} from now."