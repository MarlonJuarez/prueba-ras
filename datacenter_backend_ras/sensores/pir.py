import time
import RPi.GPIO as GPIO

class PIRSensor:
    def __init__(self, pin=17, cooldown_time=2.0, active_window=5.0):
        """
        Inicializa el sensor PIR con control de tiempo
        
        Args:
            pin: Pin GPIO donde está conectado el PIR
            cooldown_time: Tiempo mínimo entre detecciones (segundos)
            active_window: Tiempo que permanece activa la detección (segundos)
        """
        self.pin = pin
        self.cooldown_time = cooldown_time
        self.active_window = active_window
        
        self.last_motion_state = False
        self.motion_detected = False
        self.last_detection_time = 0
        self.detection_start_time = 0
        
        GPIO.setup(self.pin, GPIO.IN)
        print(f"[PIR] Sensor inicializado en pin {self.pin}")
        print(f"[PIR] Cooldown: {cooldown_time}s, Ventana activa: {active_window}s")
    
    def detect_motion(self):
        """
        Detecta movimiento con el sensor PIR usando ventana de tiempo
        - Una vez detectado, permanece activo por active_window segundos
        - Después requiere cooldown_time antes de nueva detección
        
        Retorna: True si hay movimiento (o está en ventana activa), False si no
        """
        current_time = time.time()
        sensor_state = GPIO.input(self.pin)
        
        # Si ya está en ventana activa, mantener detección
        if self.motion_detected:
            time_since_detection = current_time - self.detection_start_time
            
            if time_since_detection < self.active_window:
                # Aún en ventana activa
                return True
            else:
                # Ventana activa expiró
                self.motion_detected = False
                self.last_detection_time = current_time
                print(f"[PIR] Ventana activa expirada ({self.active_window}s)")
                return False
        
        # Nueva detección
        if sensor_state == GPIO.HIGH:
            # Verificar si pasó el cooldown desde última detección
            time_since_last = current_time - self.last_detection_time
            
            if time_since_last >= self.cooldown_time:
                self.motion_detected = True
                self.detection_start_time = current_time
                print(f"[PIR] Movimiento detectado - Activo por {self.active_window}s")
                return True
            else:
                # Aún en cooldown
                remaining = self.cooldown_time - time_since_last
                if self.last_motion_state != sensor_state:
                    print(f"[PIR] En cooldown - {remaining:.1f}s restantes")
                return False
        
        # Actualizar estado para debug
        if sensor_state != self.last_motion_state:
            if not sensor_state:
                print("[PIR] Sin movimiento")
        
        self.last_motion_state = sensor_state
        return False
    
    def get_state(self):
        """Retorna el estado actual del sensor sin procesamiento de tiempo"""
        return GPIO.input(self.pin)
    
    def is_in_active_window(self):
        """Verifica si está actualmente en ventana activa"""
        return self.motion_detected
    
    def get_time_remaining(self):
        """Retorna tiempo restante en ventana activa (0 si no está activa)"""
        if self.motion_detected:
            current_time = time.time()
            elapsed = current_time - self.detection_start_time
            remaining = self.active_window - elapsed
            return max(0, remaining)
        return 0
    
    def get_status(self):
        """Retorna información completa del estado del sensor"""
        current_time = time.time()
        return {
            "motion_detected": self.motion_detected,
            "sensor_state": GPIO.input(self.pin),
            "time_since_detection": current_time - self.detection_start_time if self.motion_detected else 0,
            "time_since_last": current_time - self.last_detection_time,
            "time_remaining": self.get_time_remaining()
        }
    
    def reset(self):
        """Reinicia el estado del sensor (útil para testing o mantenimiento)"""
        self.motion_detected = False
        self.last_detection_time = time.time()
        self.detection_start_time = 0
        print("[PIR] Sensor reiniciado")
    
    def cleanup(self):
        """Limpia recursos del sensor"""
        print("[PIR] Sensor PIR limpiado")