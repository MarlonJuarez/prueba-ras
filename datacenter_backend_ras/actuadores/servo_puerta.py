import time
import RPi.GPIO as GPIO

class ServoDoor:
    def __init__(self, pin=18):
        self.pin = pin
        self.status = "CLOSED"
        
        GPIO.setup(self.pin, GPIO.OUT)
        self.pwm = GPIO.PWM(self.pin, 50)
        self.pwm.start(0)
        
        print(f"[SERVO] Servo inicializado en pin {self.pin} - Posición: CERRADA")
    
    def move(self, angle):
        """Mueve el servo al ángulo especificado"""
        duty = 2 + (angle / 18)
        self.pwm.ChangeDutyCycle(duty)
        time.sleep(0.6)
        self.pwm.ChangeDutyCycle(0)
    
    def open(self):
        """Abre la puerta (90 grados)"""
        if self.status == "CLOSED":
            print("[SERVO] Abriendo puerta...")
            self.move(90)
            self.status = "OPEN"
            print("[SERVO] Puerta abierta")
            return True
        return False
    
    def close(self):
        """Cierra la puerta (0 grados)"""
        if self.status == "OPEN":
            print("[SERVO] Cerrando puerta...")
            self.move(0)
            self.status = "CLOSED"
            print("[SERVO] Puerta cerrada")
            return True
        return False
    
    def get_status(self):
        return self.status
    
    def is_open(self):
        return self.status == "OPEN"
    
    def is_closed(self):
        return self.status == "CLOSED"
    
    def cleanup(self):
        self.pwm.stop()
        print("[SERVO] Servo detenido")