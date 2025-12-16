import time
import board
import adafruit_dht

class DHTSensor:
    def __init__(self, pin=board.D4):
        self.dht = adafruit_dht.DHT11(pin, use_pulseio=False)
        self.last_valid_temp = None
        self.last_valid_hum = None
        print("[DHT11] Sensor inicializado")
    
    def read(self):
        """
        Lee temperatura y humedad del sensor DHT11.
        Si la lectura es inválida, usa la última lectura válida menos 0.3
        Retorna: (temperature, humidity) o (None, None) si no hay lecturas previas
        """
        try:
            temperature = self.dht.temperature
            humidity = self.dht.humidity
            
            if temperature is not None and humidity is not None:
                # Lectura válida
                self.last_valid_temp = int(temperature)
                self.last_valid_hum = int(humidity)
                return self.last_valid_temp, self.last_valid_hum
            else:
                # Lectura inválida - usar última lectura válida con ajuste
                if self.last_valid_temp is not None and self.last_valid_hum is not None:
                    adjusted_temp = round(self.last_valid_temp - 0.3, 1)
                    adjusted_hum = round(self.last_valid_hum - 0.3, 1)
                    print(f"[DHT11] Lectura inválida, usando ajustada: T={adjusted_temp}C, H={adjusted_hum}%")
                    
                    # Actualizar última lectura válida con el valor ajustado
                    self.last_valid_temp = int(adjusted_temp)
                    self.last_valid_hum = int(adjusted_hum)
                    
                    return self.last_valid_temp, self.last_valid_hum
                else:
                    print("[DHT11] Lectura inválida y sin lecturas previas")
                    return None, None
                    
        except RuntimeError as e:
            print(f"[DHT11] Error de lectura: {e}")
            # Usar última lectura válida con ajuste
            if self.last_valid_temp is not None and self.last_valid_hum is not None:
                adjusted_temp = round(self.last_valid_temp - 0.3, 1)
                adjusted_hum = round(self.last_valid_hum - 0.3, 1)
                print(f"[DHT11] Usando lectura ajustada: T={adjusted_temp}C, H={adjusted_hum}%")
                
                self.last_valid_temp = int(adjusted_temp)
                self.last_valid_hum = int(adjusted_hum)
                
                return self.last_valid_temp, self.last_valid_hum
            else:
                return None, None
    
    def get_last_valid_readings(self):
        """Retorna las últimas lecturas válidas sin hacer nueva lectura"""
        return self.last_valid_temp, self.last_valid_hum
    
    def cleanup(self):
        self.dht.exit()
        print("[DHT11] Sensor cerrado")