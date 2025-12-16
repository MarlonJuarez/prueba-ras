import time
import RPi.GPIO as GPIO

class BuzzerControl:
    def __init__(self, pin=23):
        self.pin = pin
        self.is_active = False
        self.pattern = None  # None, "continuous", "intermittent", "alarm"
        self.last_toggle = time.time()
        self.toggle_state = False
        
        GPIO.setup(self.pin, GPIO.OUT)
        GPIO.output(self.pin, GPIO.LOW)
        
        print(f"[BUZZER] Buzzer inicializado en pin {self.pin}")
    
    def turn_on_continuous(self):
        """Enciende el buzzer en modo continuo (alarma de temperatura)"""
        self.is_active = True
        self.pattern = "continuous"
        GPIO.output(self.pin, GPIO.HIGH)
    
    def turn_on_intermittent(self):
        """Enciende el buzzer en modo intermitente (alarma de humedad)"""
        self.is_active = True
        self.pattern = "intermittent"
    
    def turn_on_alarm(self):
        """Enciende el buzzer en modo alarma (intrusión)"""
        self.is_active = True
        self.pattern = "alarm"
        GPIO.output(self.pin, GPIO.HIGH)
    
    def turn_off(self):
        """Apaga el buzzer"""
        if self.is_active:
            self.is_active = False
            self.pattern = None
            GPIO.output(self.pin, GPIO.LOW)
    
    def update(self):
        """
        Actualiza el estado del buzzer según el patrón activo
        Debe llamarse en cada ciclo del loop principal
        """
        if not self.is_active:
            return
        
        now = time.time()
        
        if self.pattern == "continuous":
            # Ya está encendido continuamente
            pass
        
        elif self.pattern == "intermittent":
            # Parpadear cada 0.25 segundos (4 veces por segundo)
            if now - self.last_toggle >= 0.25:
                self.toggle_state = not self.toggle_state
                GPIO.output(self.pin, GPIO.HIGH if self.toggle_state else GPIO.LOW)
                self.last_toggle = now
        
        elif self.pattern == "alarm":
            # Ya está encendido continuamente para alarma
            pass
    
    def get_status(self):
        """Retorna el estado y patrón actual"""
        return {
            "active": self.is_active,
            "pattern": self.pattern
        }
    
    def cleanup(self):
        GPIO.output(self.pin, GPIO.LOW)
        print("[BUZZER] Buzzer apagado")