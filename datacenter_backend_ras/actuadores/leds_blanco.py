import time
import RPi.GPIO as GPIO

class WhiteLEDs:
    def __init__(self, pin=27):
        self.pin = pin
        self.is_on = False
        self.last_motion_time = 0
        self.timeout = 15  # Segundos para apagar después de última detección
        
        GPIO.setup(self.pin, GPIO.OUT)
        GPIO.output(self.pin, GPIO.LOW)
        
        print(f"[WHITE_LEDS] LEDs blancos inicializados en pin {self.pin} (3 LEDs en paralelo)")
    
    def turn_on(self):
        """Enciende los LEDs blancos"""
        if not self.is_on:
            GPIO.output(self.pin, GPIO.HIGH)
            self.is_on = True
            self.last_motion_time = time.time()
    
    def turn_off(self):
        """Apaga los LEDs blancos"""
        if self.is_on:
            GPIO.output(self.pin, GPIO.LOW)
            self.is_on = False
    
    def update_with_motion(self, motion_detected):
        """
        Actualiza el estado de los LEDs según detección de movimiento
        Enciende si hay movimiento, mantiene encendido por 15 segundos después
        """
        if motion_detected:
            self.turn_on()
            self.last_motion_time = time.time()
        else:
            # Apagar si han pasado 15 segundos sin movimiento
            if self.is_on and (time.time() - self.last_motion_time >= self.timeout):
                self.turn_off()
    
    def get_status(self):
        """Retorna el estado actual de los LEDs"""
        return "ON" if self.is_on else "OFF"
    
    def cleanup(self):
        GPIO.output(self.pin, GPIO.LOW)
        print("[WHITE_LEDS] LEDs blancos apagados")