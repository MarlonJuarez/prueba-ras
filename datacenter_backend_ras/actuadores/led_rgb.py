import time
import RPi.GPIO as GPIO

class RGBLed:
    def __init__(self, pin_r=5, pin_g=6, pin_b=13):
        self.pin_r = pin_r
        self.pin_g = pin_g
        self.pin_b = pin_b
        
        self.blink_state = False
        self.last_blink = time.time()
        self.current_color = None
        self.is_blinking = False
        
        GPIO.setup(self.pin_r, GPIO.OUT)
        GPIO.setup(self.pin_g, GPIO.OUT)
        GPIO.setup(self.pin_b, GPIO.OUT)
        
        self.set_color(0, 0, 0)
        
        print(f"[RGB] LED RGB inicializado en pines R={pin_r}, G={pin_g}, B={pin_b}")
    
    def set_color(self, r, g, b):
        """
        Establece el color del LED RGB
        r, g, b: 0 (apagado) o 1 (encendido)
        """
        GPIO.output(self.pin_r, r)
        GPIO.output(self.pin_g, g)
        GPIO.output(self.pin_b, b)
        self.current_color = (r, g, b)
        self.is_blinking = False
    
    def set_green(self):
        """LED verde fijo (sistema normal)"""
        self.set_color(0, 1, 0)
    
    def set_yellow(self):
        """LED amarillo fijo"""
        self.set_color(1, 1, 0)
    
    def set_red(self):
        """LED rojo fijo"""
        self.set_color(1, 0, 0)
    
    def set_blue(self):
        """LED azul fijo"""
        self.set_color(0, 0, 1)
    
    def off(self):
        """Apaga el LED"""
        self.set_color(0, 0, 0)
    
    def start_blink(self, color):
        """
        Inicia parpadeo del LED
        color: "GREEN", "YELLOW", "RED_BLUE"
        """
        self.is_blinking = True
        self.current_color = color
    
    def update(self):
        """
        Actualiza el estado del LED si está parpadeando
        Debe llamarse en cada ciclo del loop principal
        """
        if not self.is_blinking:
            return
        
        now = time.time()
        
        # Parpadear cada 0.5 segundos
        if now - self.last_blink >= 0.5:
            self.blink_state = not self.blink_state
            self.last_blink = now
            
            if self.blink_state:
                if self.current_color == "GREEN":
                    self.set_color(0, 1, 0)
                elif self.current_color == "YELLOW":
                    self.set_color(1, 1, 0)
                elif self.current_color == "RED_BLUE":
                    # Alternar entre rojo y azul
                    if int(now) % 2 == 0:
                        self.set_color(1, 0, 0)  # Rojo
                    else:
                        self.set_color(0, 0, 1)  # Azul
            else:
                self.set_color(0, 0, 0)  # Apagar
    
    def cleanup(self):
        self.off()
        print("[RGB] LED RGB apagado")