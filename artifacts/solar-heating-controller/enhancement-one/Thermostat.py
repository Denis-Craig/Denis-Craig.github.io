#
# Solar Chamber Controller
#
# This Python program controls a solar-heating chamber prototype.
# It runs on a Raspberry Pi test circuit and coordinates temperature
# monitoring, solar-baffle positioning, LED status indicators, LCD output,
# button input, and serial status reporting.
#
# Functionality:
#
# This thermostat manages a solar-heating chamber with two states: off and on.
#
# The controller uses indoor and chamber temperature readings to calculate
# the solar-baffle position. After three consecutive missing readings, it
# closes the baffles as a safety precaution.
#
# The red LED shows that solar heating is enabled. The blue LED shows that
# the baffles are open.
#
# The green button toggles solar heating. The red and blue buttons increase
# and decrease the temperature set point.
#
# The LCD displays the date and time, alternating its second line between
# indoor temperature and solar-controller status.
#
# The thermostat sends a status update over the serial connection every
# 60 seconds.
#
#------------------------------------------------------------------
# Change History
#------------------------------------------------------------------
# Version   |   Description
#------------------------------------------------------------------
#    1          Initial Development
#------------------------------------------------------------------
#    1.1    |   Solar controller: dual sensors, baffle control, LED
#           |   status, and 60-second monitoring
#------------------------------------------------------------------

# Standard library
from datetime import datetime
from math import floor
from threading import Thread
from time import sleep

# Hardware and third-party libraries
import adafruit_ahtx0
import adafruit_dht
import adafruit_character_lcd.character_lcd as characterlcd
import board
import digitalio
import serial
from gpiozero import Button, PWMLED
from statemachine import State, StateMachine

# Application modules
from solar_control import SolarController
from temperature_sensor import TemperatureSensor

DEBUG = True

i2c = board.I2C()

indoor_sensor = TemperatureSensor(adafruit_ahtx0.AHTx0(i2c))
chamber_sensor = TemperatureSensor(adafruit_dht.DHT22(board.D4, use_pulseio=False))

ser = serial.Serial(
        port='/dev/ttyS0', # This would be /dev/ttyAM0 prior to Raspberry Pi 3
        baudrate = 115200, # This sets the speed of the serial interface in
                           # bits/second
        parity=serial.PARITY_NONE,      # Disable parity
        stopbits=serial.STOPBITS_ONE,   # Serial protocol will use one stop bit
        bytesize=serial.EIGHTBITS,      # We are using 8-bit bytes 
        timeout=1          # Configure a 1-second timeout
)

# Our two LEDs, utilizing GPIO 18, and GPIO 23
redLight = PWMLED(18)
blueLight = PWMLED(23)


class ManagedDisplay():
    """Manage output to the 16x2 LCD display."""
    def __init__(self):
        self.lcd_rs = digitalio.DigitalInOut(board.D17)
        self.lcd_en = digitalio.DigitalInOut(board.D27)
        self.lcd_d4 = digitalio.DigitalInOut(board.D5)
        self.lcd_d5 = digitalio.DigitalInOut(board.D6)
        self.lcd_d6 = digitalio.DigitalInOut(board.D13)
        self.lcd_d7 = digitalio.DigitalInOut(board.D26)

        # Modify this if you have a different sized character LCD
        self.lcd_columns = 16
        self.lcd_rows = 2 

        # Initialise the lcd class
        self.lcd = characterlcd.Character_LCD_Mono(self.lcd_rs, self.lcd_en, 
                    self.lcd_d4, self.lcd_d5, self.lcd_d6, self.lcd_d7, 
                    self.lcd_columns, self.lcd_rows)

        # wipe LCD screen before we start
        self.lcd.clear()

   
    # cleanupDisplay - Method used to cleanup the digitalIO lines that
    # are used to run the display.

    def cleanupDisplay(self):
        # Clear the LCD first - otherwise we won't be abe to update it.
        self.lcd.clear()
        self.lcd_rs.deinit()
        self.lcd_en.deinit()
        self.lcd_d4.deinit()
        self.lcd_d5.deinit()
        self.lcd_d6.deinit()
        self.lcd_d7.deinit()
        
    # clear - Convenience method used to clear the display
    def clear(self):
        self.lcd.clear()

    # updateScreen - Convenience method used to update the message.
    def updateScreen(self, message):
        self.lcd.clear()
        self.lcd.message = message
  

# Initialize our display

screen = ManagedDisplay()


class TemperatureMachine(StateMachine):
    """Manage solar-heating state, sensor monitoring, baffle control, and LEDs."""
    def __init__(self):
        super().__init__()
        self.solar_controller = SolarController()
        self.consecutive_missing_readings = 0

    
    off = State(initial = True)  
    on = State()  

    setPoint = 72 

    cycle = (
        off.to(on) |
        on.to(off)
    )

    def on_enter_on(self):
        redLight.on()
        blueLight.off()

        if(DEBUG):
            print("Solar heating enabled")

    def on_enter_off(self):
        redLight.off()
        blueLight.off()

        if(DEBUG):
            print("Solar heating disabled") 
    
    def processTempStateButton(self):
        self.cycle()

        if self.current_state.id == "off":
            self.solar_controller.update(
                enabled=False,
                indoor_temp=None,
                chamber_temp=None,
                setpoint=self.setPoint
            )

        if DEBUG:
            print(f"Solar controller: {self.current_state.id.upper()}")

    def processTempIncButton(self):
        if(DEBUG):
            print("Increasing Set Point")
        self.setPoint = self.setPoint + 1
        self.updateLights()

    def processTempDecButton(self):
        if(DEBUG):
            print("Decreasing Set Point")
        self.setPoint = self.setPoint - 1
        self.updateLights()

    def updateLights(self):
        redLight.off()
        blueLight.off()

        if self.current_state.id == 'on':
            redLight.on()

            if self.solar_controller.baffle_position > 0:
                blueLight.on()

    # TODO: Use this Boolean readiness check in updateSolarControl() if
    # SolarController requires caller-side gating before opening baffles.
    def solarHeatingAvailable(self):
        if self.current_state.id != "on":
            return False
        
        indoor_temperature = indoor_sensor.get_fahrenheit()

        if indoor_temperature is None:
            return False

        return indoor_temperature < self.setPoint

    def updateSolarControl(self):
        indoor_temperature = indoor_sensor.get_fahrenheit()
        chamber_temperature = chamber_sensor.get_fahrenheit()

        if indoor_temperature is None or chamber_temperature is None:
            self.consecutive_missing_readings += 1

            if self.consecutive_missing_readings < 3:
                return self.solar_controller.baffle_position

            position = self.solar_controller.update(
                enabled=False,
                indoor_temp=None,
                chamber_temp=None,
                setpoint=self.setPoint
            )
            self.updateLights()
            return position

        self.consecutive_missing_readings = 0

        position = self.solar_controller.update(
            enabled=self.current_state.id == "on",
            indoor_temp=indoor_temperature,
            chamber_temp=chamber_temperature,
            setpoint=self.setPoint
        )

        self.updateLights()

        if DEBUG:
            print(f"Solar baffle position: {position}%")
        
        return position

    def run(self):
        myThread = Thread(target=self.manageMyDisplay)
        myThread.start()
    
    def setupSerialOutput(self):
        temperature = indoor_sensor.get_fahrenheit()

        if temperature is None:
            return f"{self.current_state.id}, ERROR, {self.setPoint}\n"

        return f"{self.current_state.id},{floor(temperature)},{self.setPoint}\n"
    
    endDisplay = False

    def manageMyDisplay(self):
        counter = 1
        altCounter = 1
        while not self.endDisplay:
            if(DEBUG):
                print("Processing Display Info...")
           
            current_time = datetime.now()
    
            ## Setup display line 1
            lcd_line_1 = datetime.now().strftime('%b %d  %H:%M:%S\n')
    
            ## Setup Display Line 2
            if(altCounter < 6):
                temperature = indoor_sensor.get_fahrenheit()

                if temperature is None:
                    lcd_line_2 = "Sensor Error\n"
                else:
                    lcd_line_2 = f"Temp: {floor(temperature)}F\n"
                altCounter += 1

            else:
                lcd_line_2 = f"Solar: {self.current_state.id.upper()}{self.setPoint}F\n"
    
                altCounter = altCounter + 1
                if(altCounter >= 11):
                    # Run the routine to update the lights every 10 seconds
                    # to keep operations smooth
                    self.updateLights()
                    altCounter = 1
    
            ## Update Display
            screen.updateScreen(lcd_line_1 + lcd_line_2)
    
            # Update solar control and server every 60 seconds
            if DEBUG:
                print(f"Counter: {counter}")

            if counter >= 60:
                if self.current_state.id == "on":
                    self.updateSolarControl()

                ser.write(self.setupSerialOutput().encode("utf-8"))
                counter = 0

            counter += 1
            sleep(1)

        ## Cleanup display
        screen.cleanupDisplay()


# Setup our State Machine
tsm = TemperatureMachine()
tsm.run()

greenButton = Button(24, bounce_time=0.1)
greenButton.when_pressed = tsm.processTempStateButton

redButton = Button(25, bounce_time=0.1)
redButton.when_pressed = tsm.processTempIncButton

blueButton = Button(12, bounce_time=0.1)
blueButton.when_pressed = tsm.processTempDecButton

repeat = True

while repeat:
    try:
        ## wait
        sleep(30)

    except KeyboardInterrupt:
        print("Cleaning up. Exiting...")

        repeat = False
        
        tsm.endDisplay = True
        sleep(1)