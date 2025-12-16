import RPi.GPIO as GPIO

class PIRSensor:
    def __init__(self, pin=17):
        self.pin = pin
        self.last_motion_state = False
        GPIO.setup(self.pin, GPIO.IN)
        print(f"[PIR] Sensor inicializado en pin {self.pin}")
    
    def detect_motion(self):
        """
        Detecta movimiento con el sensor PIR
        Retorna: True si hay movimiento, False si no
        """
        motion = GPIO.input(self.pin)
        
        # Solo imprimir cuando cambia el estado
        if motion != self.last_motion_state:
            if motion:
                print("[PIR] Movimiento detectado")
            else:
                print("[PIR] Sin movimiento")
            self.last_motion_state = motion
        
        return motion
    
    def get_state(self):
        """Retorna el estado actual sin imprimir"""
        return GPIO.input(self.pin)