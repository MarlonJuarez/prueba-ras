import RPi.GPIO as GPIO
from datetime import datetime

class FanControl:
    def __init__(self, pin=24):
        self.pin = pin
        self.is_active = False
        self.manual_override = False
        self.start_time = None
        
        GPIO.setup(self.pin, GPIO.OUT)
        GPIO.output(self.pin, GPIO.LOW)
        
        print(f"[FAN] Ventilador inicializado en pin {self.pin}")
    
    def turn_on(self, reason="auto"):
        """Enciende el ventilador"""
        if not self.is_active:
            self.is_active = True
            self.start_time = datetime.now()
            GPIO.output(self.pin, GPIO.HIGH)
            print(f"[FAN] Ventilador encendido ({reason})")
            return True
        return False
    
    def turn_off(self, reason="auto"):
        """Apaga el ventilador"""
        if self.is_active:
            self.is_active = False
            GPIO.output(self.pin, GPIO.LOW)
            
            duration = None
            if self.start_time:
                duration = (datetime.now() - self.start_time).total_seconds()
                print(f"[FAN] Ventilador apagado ({reason}) - Duración: {int(duration)}s")
            else:
                print(f"[FAN] Ventilador apagado ({reason})")
            
            return True, duration
        return False, None
    
    def control_by_temperature(self, temperature):
        """
        Controla el ventilador según la temperatura
        Temperatura >= 24°C: encender
        Temperatura < 24°C: apagar (si no hay override manual)
        Retorna: (changed, action) donde changed indica si hubo cambio
        """
        should_be_on = temperature >= 24
        
        if should_be_on and not self.is_active:
            self.turn_on("temperatura")
            return True, "ON"
        elif not should_be_on and self.is_active and not self.manual_override:
            success, duration = self.turn_off("temperatura")
            if success:
                return True, "OFF", duration
        
        return False, None
    
    def set_manual_override(self, enable):
        """Activa/desactiva control manual"""
        self.manual_override = enable
        if enable:
            print("[FAN] Control manual activado")
            self.turn_on("manual")
        else:
            print("[FAN] Control manual desactivado")
    
    def get_status(self):
        """Retorna el estado actual del ventilador"""
        return "ON" if self.is_active else "OFF"
    
    def get_start_time(self):
        """Retorna el tiempo de inicio si está activo"""
        return self.start_time
    
    def cleanup(self):
        GPIO.output(self.pin, GPIO.LOW)
        print("[FAN] Ventilador apagado")