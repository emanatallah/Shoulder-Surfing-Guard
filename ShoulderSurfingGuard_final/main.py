"""Shoulder Surfing Guard - main loop + Streamlit UI.
Run:  streamlit run main.py

REVISION 3 — fixes from the independent external review (see REVIEW.md):
  * FAIL-CLOSED, not fail-open. A frame error no longer shows a green
    "Low" badge: it shows an "Error" badge, and after 10 consecutive
    errors the run stops. If the YOLO phone model is unavailable,
    a warning is shown in the UI instead of silently returning
    phone_detected=False on every frame.
  * LevelSmoother is now WIRED IN. The smoother existed in risk.py but
    main.py never used it, so the badge flickered on single bad frames.
    The instant level from get_risk() is smoothed (5 identical readings,
    2 s before lowering) and the badge / blur / log all use the
    SMOOTHED level. process() itself stays pure/instant for tests.
  * PERFORMANCE: YOLO phone detection runs every PHONE_EVERY_N frames
    (default 5) in Real mode and reuses the last result in between;
    MediaPipe face detection still runs every frame. Stubs are cheap
    and run every frame.
  * BLUR SCOPE — read this before demoing: blurring the camera feed
    inside Streamlit does NOT blur the user's real screen. That is a
    limitation of any browser app. The "Fullscreen screen cover"
    checkbox launches overlay.py (tkinter, separate process) which
    covers the primary display when the smoothed level is Medium/High.
    It is an opaque cover, not a live blur — see overlay.py.
  * THRESHOLD is no longer a magic constant in code only: a sidebar
    slider (default 0.03) passes close_threshold into get_risk().
    It is still uncalibrated — calibrate it on real video.
  * "I am holding a phone" checkbox: the user's own phone in their
    hand otherwise raises High. When checked, phone detection is
    ignored (explicitly, with a warning shown) instead of silently.
  * DEDUP: normalise / blur / the risk rule live in risk_core.py only.
    main.py's fallback calls risk_core directly; risk.py is a wrapper.
  * use_container_width (deprecated) -> width="stretch" for the table.
"""
import os
import platform
import subprocess
import sys
import time

import cv2
import numpy as np
import streamlit as st

import ui_log
import stubs
import risk_core
try:
    import overlay as _overlay
except Exception:
    _overlay = None  # overlay.py missing -> screen cover unavailable

# ---------- try real modules, fall back to stubs ----------
IMPORT_NOTES = []
try:
    import face_detect as _fd
except Exception as e:
    _fd = None
    IMPORT_NOTES.append(f"face_detect: {type(e).__name__}: {e}")
try:
    import phone_detect as _pd
except Exception as e:
    _pd = None
    IMPORT_NOTES.append(f"phone_detect: {type(e).__name__}: {e}")
try:
    import risk as _risk
except Exception as e:
    _risk = None
    IMPORT_NOTES.append(f"risk: {type(e).__name__}: {e}")

REAL_AVAILABLE = _fd is not None and _pd is not None and _risk is not None
COLORS = {"Low": "#2ecc71", "Medium": "#f1c40f", "High": "#e74c3c", "Error": "#7f8c8d"}
LEVELS = ("Low", "Medium", "High")
PHONE_EVERY_N = 5


# ---------- safe risk / blur: canonical logic lives in risk_core ----------
def stub_risk(face_result, phone_result, close_threshold=risk_core.CLOSE_AREA_THRESHOLD):
    """Fallback rule, identical to risk.py — via risk_core, not a copy."""
    return risk_core.get_risk_rule(face_result, phone_result, close_threshold)


def _local_blur(frame, level):
    return risk_core.apply_blur_rule(frame, level)


def safe_get_risk(face_result, phone_result, close_threshold=risk_core.CLOSE_AREA_THRESHOLD):
    """Call the real risk.get_risk() if it behaves; else the local rule."""
    norm = risk_core.normalize_face_result(face_result)
    real = getattr(_risk, "get_risk", None) if _risk is not None else None
    if real is not None:
        try:
            risk = real(norm, phone_result or {}, close_threshold)
            level = (risk or {}).get("level")
            if level in LEVELS:
                return {"level": level, "reason": str((risk or {}).get("reason", ""))}
        except TypeError:
            try:  # older risk.get_risk without the threshold argument
                risk = real(norm, phone_result or {})
                level = (risk or {}).get("level")
                if level in LEVELS:
                    return {"level": level, "reason": str((risk or {}).get("reason", ""))}
            except Exception:
                pass
        except Exception:
            pass
    return stub_risk(norm, phone_result, close_threshold)


def safe_apply_blur(frame, level):
    real = getattr(_risk, "apply_blur", None) if _risk is not None else None
    if real is not None:
        try:
            out = real(frame, level)
            if out is not None and getattr(out, "shape", None) == getattr(frame, "shape", None):
                return out
        except Exception:
            pass
    return _local_blur(frame, level)


def _phone_model_error():
    """Live phone-model error, or None. Never crashes if the module
    has no such accessor (old phone_detect.py)."""
    if _pd is None:
        return None
    getter = getattr(_pd, "get_model_error", None)
    if callable(getter):
        try:
            return getter()
        except Exception:
            return None
    return getattr(_pd, "MODEL_ERROR", None)


# Backwards-compatible names (test_risk.py / test_blur.py use these).
get_risk = safe_get_risk
apply_blur = safe_apply_blur


def demo_frame(t):
    """Synthetic frame for testing without a camera."""
    f = np.full((360, 480, 3), 40, np.uint8)
    cv2.putText(f, "DEMO FRAME", (120, 150), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)
    cv2.putText(f, f"t={t:.1f}s", (190, 220), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (200, 200, 50), 2)
    f[::30, :] = (90, 90, 90)
    f[:, ::30] = (90, 90, 90)
    return f


def process(frame, use_real, detector, scenario,
            close_threshold=risk_core.CLOSE_AREA_THRESHOLD,
            phone_result=None, run_phone=True):
    """detect_faces -> detect_phone -> get_risk -> apply_blur.

    phone_result / run_phone implement the N-frame phone cache: pass
    run_phone=False with the last phone_result to reuse it. In Stub
    mode phone detection is cheap and always runs.
    Raises RuntimeError if Real mode was asked for but a module is
    missing, ValueError for an unknown stub scenario. Never crashes
    with IndexError/KeyError on inconsistent detector output.
    """
    if use_real:
        if _fd is None or _pd is None:
            missing = [n for n, m in (("face_detect", _fd), ("phone_detect", _pd)) if m is None]
            raise RuntimeError(f"Real modules not available: {', '.join(missing)}. Switch to Stubs.")
        face_result = _fd.detect_faces(frame, detector)
        if phone_result is None or run_phone:
            phone_result = _pd.detect_phone(frame)
    else:
        face_result = stubs.stub_detect_faces(frame, scenario=scenario)
        phone_result = stubs.stub_detect_phone(frame, scenario=scenario)
    norm = risk_core.normalize_face_result(face_result)
    risk = safe_get_risk(norm, phone_result, close_threshold)
    out = safe_apply_blur(frame, risk["level"])
    return out, risk, norm, phone_result


# ---------- camera / detector / overlay helpers ----------
def open_camera(index=0):
    """Open a camera. On Windows CAP_DSHOW avoids the slow default backend."""
    if platform.system() == "Windows":
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if cap.isOpened():
            return cap
        cap.release()
    cap = cv2.VideoCapture(index)
    return cap if cap.isOpened() else None


def _make_detector():
    if _fd is None:
        raise RuntimeError("face_detect module is not available.")
    mp_face = getattr(_fd, "mp_face", None)
    if mp_face is None:
        raise RuntimeError(
            "face_detect.py does not expose 'mp_face'. It must expose "
            "mp_face = mp.solutions.face_detection (mediapipe 0.10.14)."
        )
    # model_selection=1: full-range model, for a person standing behind
    # you (up to ~5 m). 0 is short-range (<2 m) and misses far faces.
    try:
        return mp_face.FaceDetection(min_detection_confidence=0.6, model_selection=1)
    except TypeError:  # a face_detect exposing a different factory
        return mp_face.FaceDetection(min_detection_confidence=0.6)


def _release_resources():
    """Release cap / detector / overlay stored in session_state."""
    _set_overlay(False)
    cap = st.session_state.get("cap")
    if cap is not None:
        try:
            cap.release()
        except Exception:
            pass
    detector = st.session_state.get("detector")
    if detector is not None:
        try:
            detector.close()
        except Exception:
            pass
    for key in ("cap", "detector", "still"):
        if key in st.session_state:
            del st.session_state[key]


def _set_overlay(active, level="High"):
    """Start/stop the fullscreen cover (overlay.py, separate process).
    Respects a manual dismiss: after the user closes the cover by
    click/Esc, it is NOT relaunched for 30 s (overlay.DISSMISS_COOLDOWN_S),
    so the user can actually reach the Stop button. Safe to call when
    tkinter / a display is unavailable: the child exits, the main app
    keeps running, and the failure is reported once via
    session_state['overlay_error'].
    """
    proc = st.session_state.get("overlay_proc")
    if not active:
        if proc is not None:
            try:
                proc.terminate()
            except Exception:
                pass
            st.session_state["overlay_proc"] = None
            st.session_state["overlay_level"] = None
        return
    if _overlay is not None and _overlay.is_cooldown_active():
        return  # user dismissed it manually; do not relaunch yet
    if st.session_state.get("overlay_error"):
        return  # the cover already failed this run; without this guard a
                # failing overlay (no display / no tkinter) would be
                # respawned on EVERY frame. The flag resets on next Start.
    if _overlay is not None and not _overlay.has_pin():
        st.session_state["overlay_error"] = (
            "Screen cover is OFF: set a PIN in the sidebar first "
            "(without one you could not close it).")
        return
    if proc is not None and proc.poll() is None and st.session_state.get("overlay_level") == level:
        return  # already showing the right level
    if proc is not None:
        try:
            proc.terminate()
        except Exception:
            pass
    overlay_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlay.py")
    if not os.path.exists(overlay_path):
        st.session_state["overlay_error"] = "overlay.py not found next to main.py."
        return
    try:
        proc = subprocess.Popen([sys.executable, overlay_path, "--level", level],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        st.session_state["overlay_error"] = f"Could not start screen cover: {e}"
        return
    st.session_state["overlay_proc"] = proc
    st.session_state["overlay_level"] = level
    time.sleep(0.05)
    if proc.poll() is not None:
        # Do not overwrite a more specific error set above (e.g. no PIN).
        # Exit code 3 = no PIN (overlay refuses to launch); 2 = no
        # display / no tkinter; anything else = it crashed on start.
        code = proc.poll()
        if code == 3:
            st.session_state["overlay_error"] = (
                "Screen cover is OFF: set a PIN in the sidebar first.")
        elif not st.session_state.get("overlay_error"):
            st.session_state["overlay_error"] = (
                f"Screen cover exited immediately (code {code}: no display / "
                "no tkinter?). Camera-feed blur is still active, but your "
                "real screen is NOT covered.")
        st.session_state["overlay_proc"] = None


def _start_source(source, file_path, use_real):
    """Open the chosen source once, on Start. Returns (ok, message)."""
    _release_resources()
    if _overlay is not None:
        _overlay.clear_flag()  # a stale Stop/dismiss from a previous run
    st.session_state["t0"] = time.time()
    st.session_state["frame_count"] = 0
    st.session_state["last_phone_result"] = None
    st.session_state["last_nonlow_reason"] = None
    st.session_state["phone_warn_shown"] = False
    st.session_state["overlay_error"] = None
    # Fresh smoother per run, so a previous run's High cannot leak in.
    st.session_state["smoother"] = risk_core.LevelSmoother()
    if source == "Image/video file":
        if not os.path.exists(file_path):
            return False, "File not found: " + file_path
        still = cv2.imread(file_path)
        if still is not None:
            st.session_state["still"] = still
            return True, ""
        cap = cv2.VideoCapture(file_path)
        if not cap.isOpened():
            cap.release()
            return False, "Could not open as image or video: " + file_path
        st.session_state["cap"] = cap
    elif source == "Camera 0":
        cap = open_camera(0)
        if cap is None:
            return False, "Camera could not be opened. Close other apps using it, or use Demo frames."
        st.session_state["cap"] = cap
    if use_real:
        try:
            st.session_state["detector"] = _make_detector()
        except Exception as e:
            _release_resources()
            return False, f"Could not create face detector: {e}"
    return True, ""


def main():
    st.set_page_config(page_title="Shoulder Surfing Guard", layout="wide")
    ui_log.init_db()
    st.title("Shoulder Surfing Guard")
    st.info("Note: the blur below blurs the camera feed in this window. "
            "It does NOT blur your real screen — tick 'Fullscreen screen cover' "
            "to cover the screen itself when risk is Medium/High.")

    if "running" not in st.session_state:
        st.session_state.running = False
    if "err_count" not in st.session_state:
        st.session_state.err_count = 0
    # Widget-state rule: holding_phone (a checkbox key) may only be reset
    # BEFORE its widget is created in this run — resetting it after the
    # sidebar is built raises StreamlitAPIException. The Stop paths below
    # set this flag; the actual reset happens here, before the sidebar.
    if st.session_state.get("_reset_holding_phone"):
        st.session_state["holding_phone"] = False
        st.session_state["_reset_holding_phone"] = False

    with st.sidebar:
        st.header("Settings")
        mode = st.radio("Detectors", ["Real modules", "Stubs"],
                        index=0 if REAL_AVAILABLE else 1)
        scenario = st.selectbox("Stub scenario", list(stubs.SCENARIOS), disabled=(mode != "Stubs"))
        source = st.radio("Video source", ["Camera 0", "Demo frames (no camera)", "Image/video file"])
        file_path = st.text_input("File path", "", disabled=(source != "Image/video file"))
        close_threshold = st.slider("Close-person threshold (area_ratio)",
                                    0.01, 0.10, 0.03, 0.01,
                                    help="2nd face above this = High. Uncalibrated: tune on real video.")
        holding_phone = st.checkbox("I am holding a phone myself",
                                    key="holding_phone",
                                    help="Your own phone in your hand otherwise raises High. "
                                         "When ticked, phone detection is ignored. "
                                         "It resets automatically when you press Stop.")
        use_overlay = st.checkbox("Fullscreen screen cover (tkinter)",
                                  help="Cover the real screen when risk is Medium/High. "
                                       "Needs a display; opaque cover, not a live blur.")
        show_debug = st.checkbox("Show detection debug",
                                 help="Show each face's area_ratio, phone confidence and "
                                      "instant vs smoothed level. Use it to calibrate the "
                                      "threshold on real video and to see which face the "
                                      "app treats as 'you' (largest) vs 'the other person'.")

    # --- main.py header note: largest-face assumption ---
    # The risk rule treats the LARGEST face as the user and faces[1] as
    # the other person. If a stranger is closer/larger than you, the
    # roles swap. The debug panel above makes that visible instead of
    # silent; there is no gaze/head-pose check in this prototype.
        if _overlay is not None:
            pin_ok = _overlay.has_pin()
            st.caption("Cover PIN: " + ("set" if pin_ok else "NOT set (cover disabled)"))
            new_pin = st.text_input("Set / change cover PIN", type="password",
                                    help="Needed to hide or stop the cover. Min 6 characters — "
                                         "longer is much stronger (a 4-digit PIN can be "
                                         "guessed offline). Forgot it? Delete overlay_pin.json "
                                         "from the project folder and set a new one.")
            if st.button("Save PIN"):
                ok_pin, pin_msg = _overlay.set_pin(new_pin)
                (st.success if ok_pin else st.error)(pin_msg)
        for n in IMPORT_NOTES:
            st.warning("Real module not loaded -> " + n)

    c1, c2 = st.columns(2)
    if c1.button("Start", type="primary"):
        if not st.session_state.running:
            use_real = (mode == "Real modules")
            if use_real and not REAL_AVAILABLE:
                st.error("Real modules are not available, switch to Stubs.")
            else:
                ok, msg = _start_source(source, file_path, use_real)
                if ok:
                    st.session_state.running = True
                    st.session_state.err_count = 0
                    st.session_state["run_mode"] = mode
                    st.session_state["run_source"] = source
                    st.session_state["run_scenario"] = scenario
                    st.session_state["run_file"] = file_path
                else:
                    st.error(msg)
    if c2.button("Stop"):
        if st.session_state.running:
            _release_resources()
            st.session_state.running = False
            # Auto-reset: a forgotten tick would otherwise disable phone
            # detection for every future run until someone unchecks it.
            # Cannot touch the widget key here (widget already built this
            # run) — set a flag; it is cleared at the top of main().
            st.session_state["_reset_holding_phone"] = True
            st.rerun()  # apply the reset + show the stopped state at once

    left, right = st.columns([3, 2])
    badge = right.empty()
    status = right.empty()
    phone_warn = right.empty()
    debug = right.empty()
    right.subheader("Recent incidents")
    table = right.empty()
    video = left.empty()

    def refresh_table():
        rows = ui_log.get_recent(20)
        table.dataframe([{k: r[k] for k in ("time", "level", "reason", "image_path")} for r in rows],
                        width="stretch")

    def show_badge(level, reason):
        color = COLORS.get(level, "#888888")
        badge.markdown(
            f"<div style='background:{color};color:white;font-size:32px;"
            f"padding:12px;border-radius:10px;text-align:center'>{level}</div>",
            unsafe_allow_html=True)
        status.write(reason)

    refresh_table()
    # The overlay's "Stop Guard" button writes a flag file; honour it
    # here, on the next rerun, so the guard actually stops.
    if _overlay is not None and _overlay.is_stop_requested():
        _overlay.clear_flag()
        _release_resources()
        st.session_state.running = False
        st.session_state["_reset_holding_phone"] = True
        show_badge("Low", "Stopped from the screen cover. Press Start.")
        return
    if not st.session_state.running:
        show_badge("Low", "Stopped. Press Start.")
        return

    if (st.session_state.get("run_mode") != mode
            or st.session_state.get("run_source") != source
            or st.session_state.get("run_scenario") != scenario
            or st.session_state.get("run_file") != file_path):
        _release_resources()
        st.session_state.running = False
        st.warning("Settings changed while running. Press Start again.")
        show_badge("Low", "Stopped (settings changed). Press Start.")
        return

    # ---- ONE frame per script run (this is what makes Stop work) ----
    use_real = (mode == "Real modules")
    cap = st.session_state.get("cap")
    still = st.session_state.get("still")
    detector = st.session_state.get("detector")
    t0 = st.session_state.get("t0", time.time())
    try:
        if cap is not None:
            ok, frame = cap.read()
            if not ok:
                if st.session_state.get("run_source") == "Image/video file":
                    # End of the video file is not an error.
                    _release_resources()
                    st.session_state.running = False
                    show_badge("Low", "Video finished. Press Start to replay.")
                    return
                raise RuntimeError("Could not read a frame from the camera.")
        elif still is not None:
            frame = still.copy()
        else:
            frame = demo_frame(time.time() - t0)

        # Phone detection every N frames in Real mode (YOLO is heavy).
        frame_count = st.session_state.get("frame_count", 0) + 1
        st.session_state["frame_count"] = frame_count
        run_phone = (not use_real) or (frame_count % PHONE_EVERY_N == 1)
        cached_phone = st.session_state.get("last_phone_result")
        out, risk, norm, phone_result = process(
            frame, use_real, detector, scenario,
            close_threshold=close_threshold,
            phone_result=cached_phone, run_phone=run_phone)
        if use_real:
            st.session_state["last_phone_result"] = phone_result
        if holding_phone and phone_result.get("phone_detected"):
            # User explicitly said the phone is theirs: recompute the
            # risk with the phone ignored, so High can then only come
            # from a second person. This is a visible, opt-in downgrade.
            risk = safe_get_risk(norm, {"phone_detected": False}, close_threshold)
            out = safe_apply_blur(frame, risk["level"])
        st.session_state.err_count = 0
    except Exception as e:
        st.session_state.err_count += 1
        # FAIL-CLOSED: never show a green Low badge for an error.
        show_badge("Error", f"Frame error ({st.session_state.err_count}): {e}")
        status.error(f"Frame error ({st.session_state.err_count}): {e}")
        if st.session_state.err_count >= 10:
            _release_resources()
            st.session_state.running = False
            st.error("Stopped after 10 consecutive frame errors.")
            return
        time.sleep(0.1)
        st.rerun()
        return

    # Phone model unavailable? Say so loudly, once per run — never silent.
    if use_real:
        perr = _phone_model_error()
        if perr is not None and not st.session_state.get("phone_warn_shown"):
            st.session_state["phone_warn_shown"] = True
            phone_warn.warning(
                f"Phone detection is OFF: model could not be loaded ({perr}). "
                "A phone in frame will NOT raise High until this is fixed.")
    if st.session_state.get("overlay_error"):
        phone_warn.warning(st.session_state["overlay_error"])

    if holding_phone and phone_result.get("phone_detected"):
        phone_warn.warning("Phone detection ignored: you said the phone is yours.")
    # Smooth the instant level, then blur / badge / log on the SMOOTHED level.
    instant_level = risk["level"]
    # FIX (3rd review): the logged reason must match the logged level.
    # The old code logged the smoothed level with the instant reason,
    # so during the 2 s lowering delay it could log "High" with
    # "No risk detected". Keep the last non-Low reason and use it
    # whenever the smoothed level is still non-Low.
    if instant_level != "Low":
        st.session_state["last_nonlow_reason"] = risk["reason"]
    smoother = st.session_state.get("smoother")
    if smoother is None:
        smoother = risk_core.LevelSmoother()
        st.session_state["smoother"] = smoother
    level = smoother.update(instant_level)
    # The old non-Low reason is only used while the SMOOTHED level is
    # still non-Low (the 2 s lowering window). Once the level is Low,
    # show the current reason, or a stale "Additional person is close."
    # stays under the green badge forever.
    if instant_level != "Low" or level == "Low":
        log_reason = risk["reason"]
    else:
        log_reason = st.session_state.get("last_nonlow_reason") or risk["reason"]
    if level != instant_level:
        out = safe_apply_blur(frame, level)
    show_badge(level, log_reason)
    if show_debug:
        faces_txt = ", ".join(
            f"#{i} area={f.get('area_ratio', 0):.3f} box={f.get('box')}"
            for i, f in enumerate(norm["faces"])) or "none"
        debug.write(
            f"Debug — instant={instant_level} smoothed={level} "
            f"threshold={close_threshold:.2f} | faces ({norm['people_count']}): {faces_txt} | "
            f"phone={phone_result.get('phone_detected')} "
            f"conf={phone_result.get('confidence', 0):.2f} "
            f"box={phone_result.get('box')} | frame #{st.session_state.get('frame_count', 0)}")
    video.image(cv2.cvtColor(out, cv2.COLOR_BGR2RGB), channels="RGB")
    if level != "Low":
        if ui_log.log_incident(level, log_reason, frame):
            refresh_table()

    if use_overlay:
        _set_overlay(level in ("Medium", "High"), level if level != "Low" else "High")
    else:
        _set_overlay(False)

    if cap is None:
        time.sleep(0.05)
    st.rerun()


if __name__ == "__main__":
    main()
