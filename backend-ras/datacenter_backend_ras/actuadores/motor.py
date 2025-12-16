import RPi.GPIO as GPIO
from datetime import datetime

class FanControl:
    def __init__(self, pin=24):
        self.pin = pin
        self.is_active = False
        self.manual_override = False
        self.start_time = None
        self.forced_by_alarm = False
        
        GPIO.setup(self.pin, GPIO.OUT)
        GPIO.output(self.pin, GPIO.LOW)
        
        print(f"[FAN] Ventilador inicializado en pin {self.pin}")
    
    def turn_on(self):
        """Enciende el ventilador"""
        if not self.is_active:
            self.is_active = True
            self.start_time = datetime.now()
            GPIO.output(self.pin, GPIO.HIGH)
            print(f"[FAN] Ventilador encendido")
            return True
        return False
    
    def turn_off(self):
        """Apaga el ventilador - RESPETA forced_by_alarm"""
        # No apagar si está forzado por alarma
        if self.forced_by_alarm:
            print(f"[FAN] Intento de apagado ignorado - Ventilador forzado por alarma")
            return False
            
        if self.is_active:
            self.is_active = False
            GPIO.output(self.pin, GPIO.LOW)
            
            duration = None
            if self.start_time:
                duration = (datetime.now() - self.start_time).total_seconds()
                print(f"[FAN] Ventilador apagado - Duración: {int(duration)}s")
            else:
                print(f"[FAN] Ventilador apagado")
            
            return True
        return False
    
    def force_turn_off(self):
        """Apaga el ventilador SIN respetar forced_by_alarm - solo para desactivar alarma"""
        if self.is_active:
            self.is_active = False
            GPIO.output(self.pin, GPIO.LOW)
            
            duration = None
            if self.start_time:
                duration = (datetime.now() - self.start_time).total_seconds()
                print(f"[FAN] Ventilador apagado FORZOSAMENTE - Duración: {int(duration)}s")
            else:
                print(f"[FAN] Ventilador apagado FORZOSAMENTE")
            
            return True
        return False
    
    def control_by_temperature(self, temperature):
        """
        Controla el ventilador según la temperatura
        Temperatura >= 24°C: encender
        Temperatura < 24°C: apagar (si no hay override manual o forzado por alarma)
        Retorna: (changed, action, duration)
        """
        # Si está forzado por alarma, ignorar control automático
        if self.forced_by_alarm:
            return False, "FORCED_BY_ALARM", None
        
        # Si hay control manual activo, respetarlo
        if self.manual_override:
            return False, "MANUAL_OVERRIDE", None
        
        should_be_on = temperature >= 24
        
        if should_be_on and not self.is_active:
            success = self.turn_on()
            if success:
                return True, "ON", None
        elif not should_be_on and self.is_active:
            # turn_off respetará forced_by_alarm automáticamente
            success = self.turn_off()
            if success:
                duration = None
                if self.start_time:
                    duration = (datetime.now() - self.start_time).total_seconds()
                return True, "OFF", duration
        
        return False, None, None
    
    def set_manual_override(self, enable):
        """Activa/desactiva control manual"""
        # No permitir control manual si está forzado por alarma
        if self.forced_by_alarm:
            print("[FAN] Control manual bloqueado - Ventilador forzado por alarma")
            return False
            
        old_manual_override = self.manual_override
        self.manual_override = enable
        
        if enable and not old_manual_override:
            # Activar control manual - encender ventilador
            print("[FAN] Control manual activado - Encendiendo ventilador")
            self.turn_on()
        elif not enable and old_manual_override:
            # Desactivar control manual - apagar ventilador
            print("[FAN] Control manual desactivado - Apagando ventilador")
            self.turn_off()
        
        return True
    
    def get_status(self):
        """Retorna el estado actual del ventilador"""
        return "ON" if self.is_active else "OFF"
    
    def get_start_time(self):
        """Retorna el tiempo de inicio si está activo"""
        return self.start_time
    
    def is_forced_by_alarm(self):
        """Retorna si el ventilador está forzado por alarma"""
        return self.forced_by_alarm
    
    def cleanup(self):
        """Limpia los recursos"""
        if self.is_active:
            GPIO.output(self.pin, GPIO.LOW)
        print("[FAN] Ventilador limpiado")
