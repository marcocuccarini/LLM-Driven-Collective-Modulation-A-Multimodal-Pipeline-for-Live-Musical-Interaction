import time
import json
import threading
import random
from pythonosc import udp_client, dispatcher, osc_server
import google.generativeai as genai

# --- 1. GEMINI API CONFIGURATION ---
# Replace with your actual API Key
genai.configure(api_key="YOUR_API_KEY_HERE")
model = genai.GenerativeModel('gemini-1.5-flash')

# --- 2. OSC CONFIGURATION ---
MAX_IP = "127.0.0.1"
SEND_PORT = 8000  # Python sends to Max
RECV_PORT = 8001  # Python receives from Max

# --- 3. SYSTEM STATE (Defined Ranges for Max/MSP) ---
# p: Pitch (0.5 - 2.0)
# f: Fragmentation (0.1 - 20.0 Hz)
# d: Dynamics/LFO (0.1 - 5.0 Hz)
# t: Timbre/Cutoff (100 - 8000 Hz)
current_params = {"p": 1.0, "f": 1.0, "d": 0.5, "t": 1000.0}
audience_buffer = []
lock = threading.Lock()

client = udp_client.SimpleUDPClient(MAX_IP, SEND_PORT)

# --- 4. PERCEPTUAL MAPPING RULES (System Prompt) ---
SYSTEM_PROMPT = """
You are a Semantic Translator for a live musical performance (ICMI 2026 Paper). 
Your task is to convert audience comments into variations for 4 audio parameters:

1. PITCH (pitchshift~): Range 0.5 (deep/heavy) to 2.0 (high/bright/thin).
2. FRAGMENTATION (gate~/rect~): Range 0.1 Hz (legato/fluid) to 20.0 Hz (flickering/granular).
3. DYNAMICS (LFO phasor~): Range 0.1 Hz (slow breathing) to 5.0 Hz (fast pulsation/tension).
4. TIMBRE (svf~ cutoff): Range 100 Hz (dark/muffled) to 8000 Hz (brilliant/transparent).

UPDATE RULES:
- Analyze all comments received in the last minute and decide the collective INTENT (-1 to +1).
- Evaluate CONFIDENCE (0 to 1) based on audience consensus.
- If they ask for "sudden" or "abrupt" changes, set CONFIDENCE to 1.0.
"""

def call_gemini(comments, state):
    """Calls Gemini API to map the natural language messages."""
    prompt = f"""
    {SYSTEM_PROMPT}
    Current Audio State: {state}
    Audience Comments (last minute): "{' | '.join(comments)}"
    
    Respond exclusively with a JSON object:
    {{
      "pitch": {{"intent": float, "confidence": float}},
      "fragmentation": {{"intent": float, "confidence": float}},
      "dynamics": {{"intent": float, "confidence": float}},
      "timbre": {{"intent": float, "confidence": float}}
    }}
    """
    try:
        response = model.generate_content(prompt, generation_config={"response_mime_type": "application/json"})
        return json.loads(response.text)
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return None

# --- 5. COLLECTIVE PROCESSING LOGIC (EVERY 60 SECONDS) ---
def processing_loop(k_interval=60):
    """System Tick: Processes the collective vote every minute."""
    global audience_buffer, current_params
    while True:
        time.sleep(k_interval)
        with lock:
            if not audience_buffer:
                print("\n[INFO] No comments received in the last minute.")
                continue
            batch = list(audience_buffer)
            audience_buffer = []

        print(f"\n--- MINUTELY ANALYSIS (Batch of {len(batch)} comments) ---")
        data = call_gemini(batch, current_params)
        
        if data:
            # Agreement Multiplier Logic (Section 3.2.2 of Paper)
            avg_conf = sum(d.get('confidence', 0.5) for d in data.values()) / 4
            
            # For a 60s loop, we use long transitions for organic evolution
            # High consensus: 10s transition. Low consensus: 30s.
            ramp_time = 10000 if avg_conf > 0.7 else 30000

            # Calculate new parameters using intent scaled by confidence
            new_params = {
                "p": max(0.5, min(2.0, current_params['p'] + (data['pitch']['intent'] * data['pitch']['confidence'] * 0.4))),
                "f": max(0.1, min(20.0, current_params['f'] + (data['fragmentation']['intent'] * data['fragmentation']['confidence'] * 5.0))),
                "d": max(0.1, min(5.0, current_params['dynamics']['intent'] * data['dynamics']['confidence'] * 1.5)),
                "t": max(100.0, min(8000.0, current_params['t'] + (data['timbre']['intent'] * data['timbre']['confidence'] * 2000.0)))
            }

            # Send OSC to Max/MSP
            client.send_message("/viola/params", [
                new_params['p'], new_params['f'], new_params['d'], new_params['t'], ramp_time
            ])

            current_params = new_params
            print(f"Update Sent -> P:{new_params['p']:.2f} F:{new_params['f']:.1f} D:{new_params['d']:.1f} T:{new_params['t']:.0f}")
            print(f"Agreement Score: {avg_conf:.2f} | Ramp Time: {ramp_time}ms")


# --- 6. DISTRIBUTED CONCERT SIMULATION (10 MINUTES) ---
def run_timed_simulation():
    """Distributes comments randomly over 10 minutes (600 seconds)."""
    scenario = [
        "I want the sound to become darker and deeper",
        "I'd like a brighter and more fragmented atmosphere, with faster movements",
        "I want a moment of building tension that then breaks abruptly",
        "I would like a clearer and more transparent color",
        "I want the rhythm to dilate and become more static",
        "I want a more muffled timbre, almost a whisper",
        "I'd like the volume to decrease, but the sound to brighten and become harsher",
        "I want a static section, without any tension"
    ]
    
    total_duration = 600  # 10 minutes in seconds
    start_time = time.time()
    
    print(f"\n[SIMULATION] Started. Expected duration: 10 minutes.")
    print(f"[SIMULATION] Messages will be 'seeded' randomly into the buffer.")

    scheduled_messages = []
    for msg in scenario:
        # Schedule time between 5s and 540s
        scheduled_time = random.uniform(5, total_duration - 60) 
        scheduled_messages.append((scheduled_time, msg))
    
    scheduled_messages.sort()

    for scheduled_time, msg in scheduled_messages:
        now = time.time() - start_time
        wait_time = scheduled_time - now
        
        if wait_time > 0:
            time.sleep(wait_time)
        
        with lock:
            audience_buffer.append(msg)
        print(f"\n[LIVE SEEDING] Injected into buffer: '{msg}'")

    print("\n--- SIMULATION COMPLETE ---")

# --- 7. OSC SERVER FOR FEEDBACK FROM MAX ---
def sync_state(address, *args):
    """Receives current state from Max to keep LLM synchronized."""
    global current_params
    if len(args) == 4:
        current_params['p'], current_params['f'], current_params['d'], current_params['t'] = args

# --- 8. MAIN EXECUTION ---
if __name__ == "__main__":
    # Setup OSC Server (Reception)
    disp = dispatcher.Dispatcher()
    disp.map("/max/state", sync_state)
    server = osc_server.ThreadingOSCUDPServer((MAX_IP, RECV_PORT), disp)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    # Start Processing Loop (60 seconds)
    threading.Thread(target=processing_loop, args=(60,), daemon=True).start()

    print("--- VIOLA CHATBOT ACTIVE (ICMI 2026) ---")
    print("Logic: Collective analysis every 60 seconds.")
    print("Commands: 'simulate' (10 min test), 'exit'.")
    
    while True:
        user_input = input("User Comment > ")
        if user_input.lower() == "exit":
            break
        elif user_input.lower() == "simulate":
            # Run simulation in a separate thread so it doesn't block input
            threading.Thread(target=run_timed_simulation, daemon=True).start()
        else:
            with lock:
                audience_buffer.append(user_input)