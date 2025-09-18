import os, time
import cv2
import mediapipe as mp

os.environ.setdefault("OPENCV_VIDEOIO_PRIORITY_MSMF", "0")

mp_drawing = mp.solutions.drawing_utils
mp_holistic = mp.solutions.holistic

# ---------- helpers camera ----------

def open_camera(preferred=None, try_range=range(0, 4)):
    """
    Essaie d'ouvrir la caméra. D'abord 'preferred' s'il est donné, puis 0..3.
    Retourne (cap, index) ou (None, None).
    """
    candidates = []
    if preferred is not None:
        candidates.append(int(preferred))
    for i in try_range:
        if i not in candidates:
            candidates.append(i)

    # Essaye d'abord CAP_DSHOW, puis fallback par défaut
    for idx in candidates:
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
        if cap and cap.isOpened():
            return cap, idx
        if cap: cap.release()
        cap = cv2.VideoCapture(idx)
        if cap and cap.isOpened():
            return cap, idx
        if cap: cap.release()
    return None, None

def _error_frame(text, w=960, h=540):
    """Crée une image JPEG avec un message d'erreur (pour streamer quand ça casse)."""
    import numpy as np
    img = (255 * np.ones((h, w, 3), dtype=np.uint8))
    cv2.putText(img, text, (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0,0,255), 3, cv2.LINE_AA)
    ok, buf = cv2.imencode(".jpg", img)
    return buf.tobytes() if ok else b""

# ---------- compteurs ----------

class LateralRaiseCounter:
    def __init__(self, threshold=0.04, injury_threshold=0.18):
        self.state = 'down'
        self.count = 0
        self.threshold = threshold
        self.injury_threshold = injury_threshold
        self.too_high = False
    def update(self, wrist_y, shoulder_y):
        self.too_high = wrist_y < (shoulder_y - self.injury_threshold)
        if self.state == 'up' and wrist_y > shoulder_y + self.threshold:
            self.state = 'down'
        elif self.state == 'down' and wrist_y < shoulder_y - self.threshold:
            self.state = 'up'
            self.count += 1
        return self.count, self.too_high

class DribbleCounter:
    def __init__(self, threshold=0.03):
        self.prev_y = None
        self.direction = None
        self.count = 0
        self.threshold = threshold
    def update(self, y):
        if self.prev_y is None:
            self.prev_y = y
            return self.count
        if self.direction != 'down' and y - self.prev_y > self.threshold:
            self.direction = 'down'
        elif self.direction == 'down' and self.prev_y - y > self.threshold:
            self.direction = 'up'
            self.count += 1
        self.prev_y = y
        return self.count

_stop_flags = {"lateral": False, "dribble": False}

def stop_stream(name: str):
    _stop_flags[name] = True

# ---------- generators ----------

def gen_lateral_raise_stream(camera_index=None):
    _stop_flags["lateral"] = False
    cap, cam_used = open_camera(camera_index)
    if not cap:
        err = _error_frame("Camera introuvable. Essaie ?cam=0,1,2 et ferme Zoom/Teams.")
        while True:
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + err + b"\r\n")
            time.sleep(1)
    # optionnel: taille raisonnable
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)

    counter = LateralRaiseCounter()
    with mp_holistic.Holistic(min_detection_confidence=0.5, min_tracking_confidence=0.5) as holistic:
        while cap.isOpened() and not _stop_flags["lateral"]:
            ok, frame = cap.read()
            if not ok: break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            res = holistic.process(rgb)
            rgb.flags.writeable = True
            image = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

            # info camera index
            cv2.putText(image, f"Camera: {cam_used}", (30, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (60,60,60), 2, cv2.LINE_AA)

            if res.pose_landmarks:
                mp_drawing.draw_landmarks(image, res.pose_landmarks, mp_holistic.POSE_CONNECTIONS)
                rw = res.pose_landmarks.landmark[mp_holistic.PoseLandmark.RIGHT_WRIST]
                rs = res.pose_landmarks.landmark[mp_holistic.PoseLandmark.RIGHT_SHOULDER]
                rep, warn = counter.update(rw.y, rs.y)
                if warn:
                    cv2.putText(image, "Mouvement trop haut: risque d'epaule", (30, 110),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,255), 3, cv2.LINE_AA)

            cv2.putText(image, f"Reps: {counter.count}", (30, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0,0,0), 3, cv2.LINE_AA)

            ok, buf = cv2.imencode(".jpg", image)
            if not ok: break
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buf.tobytes() + b"\r\n")
    if cap: cap.release()
    _stop_flags["lateral"] = False

def gen_dribble_stream(camera_index=None):
    _stop_flags["dribble"] = False
    cap, cam_used = open_camera(camera_index)
    if not cap:
        err = _error_frame("Camera introuvable. Essaie ?cam=0,1,2 et ferme Zoom/Teams.")
        while True:
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + err + b"\r\n")
            time.sleep(1)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)

    counter = DribbleCounter()
    with mp_holistic.Holistic(min_detection_confidence=0.5, min_tracking_confidence=0.5) as holistic:
        while cap.isOpened() and not _stop_flags["dribble"]:
            ok, frame = cap.read()
            if not ok: break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            res = holistic.process(rgb)
            rgb.flags.writeable = True
            image = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

            cv2.putText(image, f"Camera: {cam_used}", (30, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (60,60,60), 2, cv2.LINE_AA)

            if res.left_hand_landmarks:
                mp_drawing.draw_landmarks(image, res.left_hand_landmarks, mp_holistic.HAND_CONNECTIONS)
                wrist_y = res.left_hand_landmarks.landmark[mp_holistic.HandLandmark.WRIST].y
                c = counter.update(wrist_y)
            elif res.right_hand_landmarks:
                mp_drawing.draw_landmarks(image, res.right_hand_landmarks, mp_holistic.HAND_CONNECTIONS)
                wrist_y = res.right_hand_landmarks.landmark[mp_holistic.HandLandmark.WRIST].y
                c = counter.update(wrist_y)
            else:
                c = counter.count

            if res.pose_landmarks:
                mp_drawing.draw_landmarks(image, res.pose_landmarks, mp_holistic.POSE_CONNECTIONS)

            cv2.putText(image, f"Dribbles: {c}", (30, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0,0,0), 3, cv2.LINE_AA)

            ok, buf = cv2.imencode(".jpg", image)
            if not ok: break
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buf.tobytes() + b"\r\n")
    if cap: cap.release()
    _stop_flags["dribble"] = False
