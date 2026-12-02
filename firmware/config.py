# Xe ket noi vao Wi-Fi phong (iPhone va may tinh cung mang nay).
WIFI_SSID = "Phong tang 2"
WIFI_PASSWORD = "55555555"
# Tai khoan dang nhap trang dieu khien.
LOGIN_USERNAME = "admin"
LOGIN_PASSWORD = "24122006"
CONNECT_TIMEOUT_SECONDS = 20

# Chi bat sau khi dien va kiem tra het thong so phan cung ben duoi.
HARDWARE_ENABLED = True  # Da sua I/O/RAM; bat GPIO de thu xe ke cao.
DRIVER_TYPE = "IN1_IN2_PWM"  # Moi motor can 2 chan chieu + 1 PWM rieng.
PWM_FREQUENCY = 1000
MAX_RPM = 120
MIN_WHEEL_RPM = 80  # Lenh joystick thap hon thi banh dung han. Do 8/11 (ke banh, ha duty dan): toc do on dinh thap nhat sau trai lui ~65, truoc phai tien ~55 RPM.
MAX_DUTY = 1.0  # Toi da 100% duty PWM cho ca 4 banh.
CONTROL_PERIOD_MS = 50
MAX_LOOP_GAP_MS = 250
ENCODER_SAMPLE_MS = 100
ENCODER_FILTER_TAU = 0.10
# Bo xung cach nhau < 4 ms (= 750 RPM banh voi dia 20 khe): do thuc te banh truoc phai
# co hang tram xung gia < 3 ms do nhieu motor; motor TT that chi ~200-300 RPM.
ENCODER_MIN_INTERVAL_US = 4000
COMMAND_TIMEOUT_MS = 1000  # Mat lenh lau hon thi tu dung; o 120 RPM xe di them toi da khoang 0,4 m.
ACCEL_RPM_PER_SECOND = 100
REVERSE_WAIT_MS = 400
REVERSE_SAFE_RPM = 5
STALL_TIMEOUT_MS = 1500
STALL_MIN_DUTY = 0.20
# Banh bao stall duoc nghi roi tu thu lai; het so lan thi cho lan keo joystick moi.
STALL_RETRY_MS = 2000
STALL_MAX_RETRIES = 3
# Banh dung yen qua BREAKAWAY_DELAY_MS ma co muc tieu RPM: cap it nhat duty nay de thang ma sat tinh.
# Tang dan tu BREAKAWAY_DUTY den khi banh nhuc nhich: banh nhay khong bi vot, banh kho van len duoc 100%.
# Do bang bench: FR (motor moi) tu dung yen on dinh tu duty 0.6 khi tien, 0.5 khi lui.
BREAKAWAY_DUTY = 0.35
BREAKAWAY_RAMP_PER_S = 1.0
BREAKAWAY_DELAY_MS = 300
# THU TAM: False chi dung banh encoder/stall loi; doi lai True sau khi thu.
STOP_ALL_ON_ENCODER_STALL = False

# Theo SO DO MOI NHAT: L298N nam phia tren ESP32 = 2 banh truoc;
# L298N phia duoi ESP32 = 2 banh sau. Test thuc te: kenh A=SAU PHAI, B=SAU TRAI.
# Trong dict, in1/in2 cua kenh B tuong ung chan that IN3/IN4 tren L298N.
MOTOR_CHANNELS = {
    "upper_a": {"in1": 27, "in2": 26, "pwm": 14},  # TRUOC TRAI: IN1, IN2, ENA
    "upper_b": {"in1": 25, "in2": 33, "pwm": 32},  # TRUOC PHAI: IN3, IN4, ENB
    "lower_a": {"in1": 17, "in2": 16, "pwm": 22},  # SAU PHAI theo test: IN1, IN2, ENA
    "lower_b": {"in1": 4, "in2": 21, "pwm": 19},   # SAU TRAI theo test: IN3, IN4, ENB
}
# GPIO encoder theo thu tu WHEELS/test da xac nhan: FL, RR, RL, FR.
ENCODER_PINS = (39, 34, 35, 36)
# 3 chan nay da duoc noi theo anh, khong duoc dung lai cho motor/encoder.
# Hien moi danh dau chan; chua chay servo hay do khoang cach trong vong PID.
SERVO_PIN = 23
ULTRASONIC_TRIGGER_PIN = 13
ULTRASONIC_ECHO_PIN = 18  # HC-SR04 ra 5 V: PHAI chia ap xuong 3,3 V truoc khi vao GPIO.

# Quet vat can. Goc duong la ben phai xe, 0 la thang phia truoc.
SCANNER_ENABLED = True
SCAN_PERIOD_MS = 5000      # Quet 13 goc mat ~3,5 s; con lai ~1,5 s nhin thang canh vat can.
# Quet day moi 10 do: diem tuong gan nhau hon (~17 cm o 1 m), noi thanh duong lien tren ban do.
SCAN_ANGLES = (-60, -50, -40, -30, -20, -10, 0, 10, 20, 30, 40, 50, 60)
SCAN_SETTLE_MS = 60        # Cho co dinh sau khi servo toi goc (chong rung) ...
SERVO_MS_PER_DEG = 2.0     # ... cong them thoi gian quay: SG90 ~0,1 s/60 do, de du 2 ms/do.
GUARD_PERIOD_MS = 100      # Giua cac lan quet: do thang phia truoc.
SCAN_MAX_CM = 150
SCAN_SAMPLES = 3           # Moi diem = trung vi 3 lan do (cach nhau 50 ms) de loc nhieu HC-SR04.
SCANNER_OFFSET_M = 0.08    # Do lai: khoang cach tu tam xe toi cam bien.
SERVO_CENTER_US = 1500     # Chinh neu cam bien chua nhin thang khi o goc 0.
SERVO_US_PER_DEG = 10.5
SERVO_INVERTED = True      # Da kiem tra 1/12: goc duong lam servo quay trai nen dao chieu.

# IMU GY-521 (MPU6050/6500) tren I2C: gyro Z do huong xe cho ban do va giu huong khi di thang.
# Xe phai DUNG YEN khoang 1 giay luc khoi dong de do do lech gyro.
IMU_SDA_PIN = 5
IMU_SCL_PIN = 15
IMU_ADDRESS = 0x68
IMU_Z_SIGN = 1             # Chip nam ngua (Z huong len). Lap up thi doi thanh -1.
IMU_CALIBRATION_SAMPLES = 200
# Giu huong: joystick lech ngang <= nguong nay coi nhu di thang, gyro tu bu cho xe khoi lech.
HEADING_HOLD_MAX_STEERING = 0.12

# 2 LED rieng (xem firmware/led.py): chan -> dien tro 220 ohm -> chan dai LED, chan ngan -> GND.
LED_ENABLED = True
LED_GREEN_PIN = 2            # Xanh: san sang (trung LED xanh tren board ESP32, khong sao).
LED_RED_PIN = 12             # Do: vat can gan / loi. GPIO12 phai THAP luc khoi dong: LED chi duoc noi xuong GND.
LED_OBSTACLE_CM = 30
HEADING_KP_RPM_PER_RAD = 150      # Lech 0,1 rad (~6 do) -> chenh 15 RPM giua hai ben.
HEADING_KD_RPM_PER_RAD_S = 20     # Giam vot khi dang quay ve huong.
HEADING_MAX_CORRECTION_RPM = 30

# Tu quay ve diem xuat phat: trang web tim duong ngan nhat (A*) tren ban do vat can,
# xe xoay tai cho cho dung huong roi di thang tung doan. Dung neu vat can gan hon RETURN_STOP_CM.
RETURN_RPM = 100
RETURN_TURN_RPM = 90
RETURN_KP_RPM_PER_RAD = 120
RETURN_ARRIVE_M = 0.08
RETURN_TURN_DONE_DEG = 8
RETURN_TURN_AGAIN_DEG = 35
RETURN_TURN_LEAD_S = 0.12    # Cat xoay som bang (toc do xoay x thoi gian nay) de bu da.
RETURN_TURN_BURST_S = 0.1    # Lech < 30 do: moi nhip xoay toi da chung nay giay.
RETURN_STOP_CM = 25
RETURN_TIMEOUT_S = 180
RETURN_MAX_WAYPOINTS = 40

# Vi tri tren ban do: can hieu chinh tren san bang tools/calibrate_track.py.
WIFI_DISABLE_POWER_SAVE = True  # Can chu y IRQ GPIO36/39 tren ESP32 classic.

# Thu tu cau hinh/test theo ket qua tren xe: truoc trai, sau phai, sau trai, truoc phai.
# Encoder da duoc nguoi dung xac nhan: FL=39, FR=36, RL=35, RR=34.
# Kenh da doi chieu bang test: FL=upper_a, FR=upper_b, RR=lower_a, RL=lower_b.
# Theo file test nguoi dung: hai motor truoc reverse=True, hai motor sau False.
# motor_channel: "upper_a", "upper_b", "lower_a", "lower_b".
# encoder_a: mot GPIO trong ENCODER_PINS, phai dung encoder cua motor do.
# Dia 20 khe, dem canh len A: 20 xung/vong NEU dia quay 1:1 voi banh.
# Duong kinh 60 mm la xap xi theo anh san pham; do lai banh thuc te de hieu chinh.
# Encoder trong anh chi co OUT (mot kenh): chi do do lon RPM, khong biet chieu.
# pid=(Kp, Ki, Kd): dau ra 0..1, sai so RPM, dt giay.
# Do tung banh, ke khong tai, pin day (11/2026): (0.008, 0.003) dao dong manh.
# Do lai 11/2026: FL (0.0022, 0.005), RR (0.001, 0.003), RL (0.002, 0.005).
# FR tam giu (0.002, 0.005): lan do cuoi banh yeu bat thuong, can do lai.
# FR voi Kp 0.003 bi bao ket. RL dao dong manh o 80-100 RPM: PID khong sua duoc.
WHEELS = [
    {"name": "front_left", "motor_channel": "upper_a",
     "encoder_a": 39, "motor_inverted": True,
     "counts_per_rev": 20, "diameter_mm": 65, "pid": (0.0015, 0.00306, 0.0)},  # 8/11 toi: it vot hon (0.0022, 0.005)
    {"name": "rear_right", "motor_channel": "lower_a",
     "encoder_a": 34, "motor_inverted": False,
     "counts_per_rev": 20, "diameter_mm": 65, "pid": (0.002, 0.005, 0.0)},
    {"name": "rear_left", "motor_channel": "lower_b",
     "encoder_a": 35, "motor_inverted": False,
     "counts_per_rev": 20, "diameter_mm": 65, "pid": (0.002, 0.005, 0.0)},
    {"name": "front_right", "motor_channel": "upper_b",
     "encoder_a": 36, "motor_inverted": True,
     "counts_per_rev": 20, "diameter_mm": 65, "pid": (0.002, 0.005, 0.0)},
]


def validate_hardware():
    """Kiem tra truoc khi khoi tao bat ky GPIO nao."""
    import math
    if not isinstance(LOGIN_USERNAME, str) or not 1 <= len(LOGIN_USERNAME) <= 64:
        raise ValueError("LOGIN_USERNAME can tu 1 den 64 ky tu")
    if not isinstance(LOGIN_PASSWORD, str) or not 1 <= len(LOGIN_PASSWORD) <= 128:
        raise ValueError("LOGIN_PASSWORD can tu 1 den 128 ky tu")
    if not HARDWARE_ENABLED:
        return
    if DRIVER_TYPE != "IN1_IN2_PWM":
        raise ValueError("Driver chua duoc ho tro: " + DRIVER_TYPE)
    if not (0 < MAX_DUTY <= 1 and 0 < MAX_RPM <= 200 and 0 <= MIN_WHEEL_RPM < MAX_RPM):
        raise ValueError("MAX_DUTY / MAX_RPM khong hop le")
    if not (0 < CONTROL_PERIOD_MS <= ENCODER_SAMPLE_MS < STALL_TIMEOUT_MS):
        raise ValueError("Chu ky dieu khien/encoder/stall khong hop le")
    if not (CONTROL_PERIOD_MS < MAX_LOOP_GAP_MS < COMMAND_TIMEOUT_MS):
        raise ValueError("MAX_LOOP_GAP_MS / COMMAND_TIMEOUT_MS khong hop le")
    if not (ACCEL_RPM_PER_SECOND > 0 and REVERSE_WAIT_MS >= ENCODER_SAMPLE_MS and REVERSE_SAFE_RPM >= 0
            and 0 < STALL_MIN_DUTY <= MAX_DUTY and STALL_RETRY_MS > 0 and STALL_MAX_RETRIES >= 0 and ENCODER_FILTER_TAU >= 0 and PWM_FREQUENCY > 0):
        raise ValueError("Thong so dieu khien khong hop le")
    if not (SCAN_PERIOD_MS > 0 and SCAN_SETTLE_MS > 0 and SCAN_ANGLES
            and all(-90 <= a <= 90 for a in SCAN_ANGLES) and GUARD_PERIOD_MS > 0 and 0 < SCAN_MAX_CM <= 400
            and 1 <= globals().get('SCAN_SAMPLES', 3) <= 7):
        raise ValueError("Thong so quet/ban do khong hop le")
    expected = ('front_left', 'rear_right', 'rear_left', 'front_right')
    if len(WHEELS) != 4 or tuple(w['name'] for w in WHEELS) != expected:
        raise ValueError("WHEELS can dung thu tu test FL, RR, RL, FR")
    pins = {SERVO_PIN, ULTRASONIC_TRIGGER_PIN, ULTRASONIC_ECHO_PIN}
    # IMU bat buoc: huong xe chi lay tu gyro.
    if IMU_SDA_PIN == IMU_SCL_PIN or IMU_SDA_PIN in pins or IMU_SCL_PIN in pins:
        raise ValueError("IMU_SDA_PIN / IMU_SCL_PIN trung chan khac")
    if not (0 <= HEADING_HOLD_MAX_STEERING < 1 and HEADING_KP_RPM_PER_RAD >= 0
            and HEADING_KD_RPM_PER_RAD_S >= 0 and HEADING_MAX_CORRECTION_RPM >= 0
            and IMU_Z_SIGN in (1, -1) and IMU_CALIBRATION_SAMPLES > 0):
        raise ValueError("Thong so IMU / giu huong khong hop le")
    pins |= {IMU_SDA_PIN, IMU_SCL_PIN}
    if globals().get('LED_ENABLED'):
        leds = {LED_GREEN_PIN, LED_RED_PIN}
        if len(leds) != 2 or leds & pins or not 0 < LED_OBSTACLE_CM <= SCAN_MAX_CM:
            raise ValueError("Thong so LED khong hop le hoac trung chan")
        pins |= leds
    channels = set()
    # Danh sach GPIO ESP32 classic co the output, loai chan flash 6..11.
    output_pins = {0, 1, 2, 3, 4, 5, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33}
    for wheel in WHEELS:
        channel = wheel['motor_channel']
        if channel not in MOTOR_CHANNELS or channel in channels:
            raise ValueError(wheel['name'] + ': can gan motor_channel rieng cho tung banh')
        channels.add(channel)
        motor_pins = MOTOR_CHANNELS[channel]
        for key in ('in1', 'in2', 'pwm', 'encoder_a'):
            pin = motor_pins[key] if key in ('in1', 'in2', 'pwm') else wheel[key]
            if type(pin) is not int or pin < 0 or pin in pins:
                raise ValueError(wheel['name'] + ': GPIO thieu, trung hoac khong hop le: ' + key)
            if key in ('in1', 'in2', 'pwm') and pin not in output_pins:
                raise ValueError(wheel['name'] + ': GPIO khong ho tro output tren ESP32 classic')
            if key == 'encoder_a' and pin not in ENCODER_PINS:
                raise ValueError(wheel['name'] + ': encoder_a phai theo ENCODER_PINS trong so do')
            pins.add(pin)
        for key in ('counts_per_rev', 'diameter_mm'):
            value = wheel[key]
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                raise ValueError(wheel['name'] + ': can dien ' + key)
        gains = wheel['pid']
        if not isinstance(gains, (tuple, list)) or len(gains) != 3:
            raise ValueError(wheel['name'] + ': can dien pid=(Kp, Ki, Kd)')
        if not all(type(k) in (int, float) and math.isfinite(k) and k >= 0 for k in gains) or not any(gains):
            raise ValueError(wheel['name'] + ': he so PID khong hop le')
