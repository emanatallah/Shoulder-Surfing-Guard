# Shoulder Surfing Guard

A Streamlit app that watches the webcam and warns you (and can cover your screen) when someone is looking over your shoulder or holding a phone near your screen.

## Features
- Face detection (MediaPipe): the largest face is treated as the user, any other face counts as a possible onlooker.
- Phone detection (YOLOv8n).
- Risk levels (Low / Medium / High) with smoothing so the level does not flicker.
- Blur of the camera preview, plus an optional fullscreen screen cover that only unlocks with a PIN.
- Incident log with saved snapshots (JPG files older than 30 days are deleted automatically).
- "Show detection debug" panel to calibrate the face-size threshold.

## Requirements
- Python 3.10 or 3.11 (not 3.12)
- A webcam (or use the built-in demo frames)

## Install (Windows)
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
`yolov8n.pt` is not included. Put it next to `main.py`, or it will be downloaded on the first phone detection (internet needed).

## Run
```
streamlit run main.py
```
Tip: try it first without a camera: choose Stubs + Demo frames, press Start, pick the High scenario, and the badge should turn red. Then press Stop.

## Tests
```
python test_risk.py
python test_blur.py
python tests/test_overlay.py
```

## Screen cover and PIN
- Set a PIN in the sidebar first (Save PIN, minimum 6 characters). The cover will not start without one.
- The cover closes only with the PIN (Hide 30 s / Stop Guard). Clicks, Esc and Alt+F4 do nothing.
- The blur in the Streamlit UI only blurs the camera preview. To cover the real screen, tick "Fullscreen screen cover".
- Forgot the PIN? Delete `overlay_pin.json` from the project folder and set a new one. There is intentionally no reset in the UI.

## Calibrating the threshold
Tick "Show detection debug" in the sidebar. It shows each face's area ratio and the threshold. Set the slider between the value for a far person and the value for a close person (default 0.03, not yet calibrated on real video).

## Known limits
- The 0.03 threshold is not calibrated on real video yet.
- The largest face is treated as the user, so if a stranger is closer to the camera the roles can swap.
- No gaze detection: anyone behind your shoulder counts, even if not looking.
- Snapshots are plain JPG files (not encrypted).
- The cover cannot stop Task Manager, Alt-Tab or Win+D, nor malware running as the same OS user.
