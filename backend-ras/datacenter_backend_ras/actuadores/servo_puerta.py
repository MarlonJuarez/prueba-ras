import time
import RPi.GPIO as GPIO

class ServoDoor:
    def __init__(self, pin=18):
        self.pin = pin
        self.status = "CLOSED"
        self.is_moving = False
        
        GPIO.setup(self.pin, GPIO.OUT)
        self.pwm = GPIO.PWM(self.pin, 50)
        self.pwm.start(0)  # Iniciar en 0 para evitar movimiento
        
        # Mover a posición de cerrado (0 grados) y detener PWM
        duty = 2.5  # 0 grados
        self.pwm.ChangeDutyCycle(duty)
        time.sleep(0.5)
        self.pwm.ChangeDutyCycle(0)  # Detener señal PWM para evitar temblor
        
        print(f"[SERVO] Servo inicializado en pin {self.pin} - Posición: CERRADA")
    
    def move(self, angle):
        """Mueve el servo al ángulo especificado"""
        self.is_moving = True
        duty = 2.5 + (angle / 18)
        self.pwm.ChangeDutyCycle(duty)
        time.sleep(0.5)
        self.pwm.ChangeDutyCycle(0)
        self.is_moving = False
    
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
        """Retorna el estado actual de la puerta"""
        return self.status
    
    def is_open(self):
        """Verifica si la puerta está abierta"""
        return self.status == "OPEN"
    
    def is_closed(self):
        """Verifica si la puerta está cerrada"""
        return self.status == "CLOSED"
    
    def cleanup(self):
        self.pwm.stop()
        print("[SERVO] Servo detenido")
