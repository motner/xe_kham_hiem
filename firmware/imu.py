"""Con quay MPU6050/6500 (GY-521) tren I2C: chi dung gyro Z de do huong xe.

Huong xe tren ban do lay tu gyro thay vi chenh lech encoder trai/phai, vi xe 4 banh
truot ngang khi re/xoay tai cho nen encoder dem sai goc. Quang duong van lay tu encoder.

Quy uoc: rate_z() tra ve rad/s, DUONG LA QUAY PHAI (theo chieu kim dong ho nhin tu tren),
cung quy uoc goc cua Odometry. Gyro chip thi duong la quay trai, nen dao dau o day.
"""
import math

_PWR_MGMT_1 = 0x6B
_SMPLRT_DIV = 0x19
_CONFIG = 0x1A
_GYRO_CONFIG = 0x1B
_WHO_AM_I = 0x75
_GYRO_ZOUT_H = 0x47
_LSB_PER_DPS = 65.5  # +-500 do/s


class Gyro:
    """Logic xu ly gyro; phan cung truyen vao qua read_raw_z() -> int (LSB).

    Tach rieng de test duoc tren may tinh.
    """

    def __init__(self, read_raw_z, sign=1, still_alpha=0.02):
        self.read_raw_z = read_raw_z
        self.sign = sign
        self.still_alpha = still_alpha
        self.bias = 0.0          # do/s
        self.rate = 0.0          # rad/s, da tru bias, duong = quay phai
        self.fault = None
        self.errors = 0
        self.calibrated = False

    def _dps(self):
        return self.read_raw_z() / _LSB_PER_DPS

    def calibrate(self, samples, wait=None):
        """Lay trung binh khi xe dung yen. Tra ve do lech chuan (do/s)."""
        total = total2 = 0.0
        for _ in range(samples):
            v = self._dps()
            total += v
            total2 += v * v
            if wait:
                wait()
        mean = total / samples
        self.bias = mean
        self.calibrated = True
        return math.sqrt(max(0.0, total2 / samples - mean * mean))

    def update(self, still):
        """Doc mot mau. still=True khi xe chac chan dung yen: cap nhat bias tu tu.

        Tra ve rad/s hoac None neu doc loi; loi 5 lan lien tiep thi dat fault (Robot dung xe).
        """
        try:
            dps = self._dps()
        except OSError:
            self.errors += 1
            if self.errors >= 5:
                self.fault = 'imu_read_error'
            return None
        self.errors = 0
        self.fault = None
        if still:
            # Bias gyro troi theo nhiet do: khi xe dung, keo bias ve gia tri do duoc.
            self.bias += self.still_alpha * (dps - self.bias)
            self.rate = 0.0
            return 0.0
        self.rate = -self.sign * math.radians(dps - self.bias)
        return self.rate

    def status(self):
        return {'ok': self.fault is None and self.calibrated, 'fault': self.fault,
                'bias_dps': round(self.bias, 3), 'rate_dps': round(math.degrees(self.rate), 2)}


def make_gyro(cfg):
    from machine import I2C, Pin
    import time
    bus = I2C(0, sda=Pin(cfg.IMU_SDA_PIN), scl=Pin(cfg.IMU_SCL_PIN), freq=400000)
    addr = cfg.IMU_ADDRESS
    bus.writeto_mem(addr, _PWR_MGMT_1, b'\x01')   # thuc day, xung nhip theo gyro X
    time.sleep_ms(100)
    who = bus.readfrom_mem(addr, _WHO_AM_I, 1)[0]
    # Loc thong thap ~10 Hz: vong dieu khien doc 20 lan/giay, loc de khong bi alias.
    bus.writeto_mem(addr, _CONFIG, b'\x05')
    bus.writeto_mem(addr, _SMPLRT_DIV, b'\x00')
    bus.writeto_mem(addr, _GYRO_CONFIG, b'\x08')  # +-500 do/s
    buf = bytearray(2)

    def read_raw_z():
        bus.readfrom_mem_into(addr, _GYRO_ZOUT_H, buf)
        v = (buf[0] << 8) | buf[1]
        return v - 65536 if v & 0x8000 else v

    gyro = Gyro(read_raw_z, cfg.IMU_Z_SIGN)
    time.sleep_ms(100)
    sd = gyro.calibrate(cfg.IMU_CALIBRATION_SAMPLES, lambda: time.sleep_ms(5))
    print('IMU: WHO_AM_I=0x%02x bias=%.2f do/s, nhieu=%.3f do/s' % (who, gyro.bias, sd))
    if sd > 1.0:
        print('IMU: xe bi rung khi hieu chinh luc khoi dong; bias se tu chinh khi xe dung yen.')
    return gyro
