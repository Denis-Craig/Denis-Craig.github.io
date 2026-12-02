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
#------------------------------------------------------------------------
# Change History
#------------------------------------------------------------------------
# Version   |   Description
#------------------------------------------------------------------------
#    1.0    |   Initial Development
#------------------------------------------------------------------------
#    1.1    |   Solar controller: dual sensors, baffle control, LED
#           |   status, and 60-second monitoring
#------------------------------------------------------------------------
#    1.2    |   Moving averages, 5°F hysteresis, sunrise/sunset
#           |   scheduling, sensor failure tracking, and setpoint limits
#------------------------------------------------------------------------
#    1.3    |   SQLite database integration, three-sensor monitoring,
#           |   hourly temperature aggregation, event logging,
#           |   database recovery, and orderly shutdown
#------------------------------------------------------------------------

# Standard library
import sqlite3
from datetime import datetime, timezone
from math import floor
from threading import Thread, Lock
from time import sleep, monotonic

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
from database_manager import DatabaseManager
from sensor_failure_tracker import SensorFailureTracker
from solar_control import SolarController
from solar_schedule import SolarSchedule
from temperature_aggregator import TemperatureAggregator
from temperature_sensor import TemperatureSensor

DEBUG = True
LOG_BAFFLE_MOVEMENTS = False

i2c = board.I2C()

indoor_sensor = TemperatureSensor(adafruit_ahtx0.AHTx0(i2c))
chamber_sensor = TemperatureSensor(adafruit_dht.DHT22(board.D4, use_pulseio=True))
outdoor_sensor = TemperatureSensor(adafruit_dht.DHT22(board.D22, use_pulseio=True))

ser = serial.Serial(
        port='/dev/ttyS0',
        baudrate = 115200,
        
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        bytesize=serial.EIGHTBITS,
        timeout=1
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

        self.lcd = characterlcd.Character_LCD_Mono(self.lcd_rs, self.lcd_en, 
                    self.lcd_d4, self.lcd_d5, self.lcd_d6, self.lcd_d7, 
                    self.lcd_columns, self.lcd_rows)

        self.lcd.clear()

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
  

screen = ManagedDisplay()


class TemperatureMachine(StateMachine):
    """Manage solar-heating state, sensor monitoring, baffle control, and LEDs."""
    def __init__(self):
        self.solar_controller = SolarController()
        self.solar_schedule = SolarSchedule()
        self.failure_tracker = SensorFailureTracker()
        self.database_manager = None
        self.initializeDatabase()
        self.pending_temperature_records = []
        self.previous_setpoint = None
        self.setpoint_lock = Lock()
        self.setpoint_log_time = None
        self.temperature_aggregator = TemperatureAggregator()
        self.sensor_status = {
            "indoor": True,
            "chamber": True,
            "outdoor": True
        }
        super().__init__()
    
    off = State(initial = True)  
    on = State()  

    setPoint = 72 

    cycle = (
        off.to(on) |
        on.to(off)
    )

    def initializeDatabase(self):
        try:
            self.database_manager = DatabaseManager()
        except (sqlite3.Error, OSError) as error:
            print(f"Database initialization error: {error}")

    def on_enter_on(self):
        redLight.on()
        blueLight.off()
        self.logEvent("STATE_CHANGE", "Solar heating enabled")

        if(DEBUG):
            print("Solar heating enabled")

    def on_enter_off(self):
        previous_position = self.solar_controller.baffle_position
        self.solar_controller.update(
            enabled=False,
            indoor_temp=None,
            chamber_temp=None,
            setpoint=self.setPoint
        )
        self.logBaffleChange(previous_position, 0)
        self.failure_tracker.reset()
        redLight.off()
        blueLight.off()
        self.logEvent("STATE_CHANGE", "Solar heating disabled")

        if(DEBUG):
            print("Solar heating disabled") 
    
    def processTempStateButton(self):
        self.cycle()

        if DEBUG:
            print(f"Solar controller: {self.current_state.id.upper()}")

    def checkSensorStatus(self, sensor_name, temperature):
        is_valid = temperature is not None

        if is_valid == self.sensor_status[sensor_name]:
            return

        self.sensor_status[sensor_name] = is_valid

        if is_valid:
            self.logEvent(
                "SENSOR_RECOVERY",
                f"{sensor_name.capitalize()} sensor recovered"
            )
        else:
            self.logEvent(
                "SENSOR_FAILURE",
                f"{sensor_name.capitalize()} sensor reading failed"
            )

    def processTempIncButton(self):
        self.adjustSetpoint(1)

    def processTempDecButton(self):
        self.adjustSetpoint(-1)

    def adjustSetpoint(self, adjustment):
        with self.setpoint_lock:
            new_setpoint = max(60, min(self.setPoint + adjustment, 85))

            if new_setpoint == self.setPoint:
                return

            if self.previous_setpoint is None:
                self.previous_setpoint = self.setPoint

            self.setPoint = new_setpoint
            self.setpoint_log_time = monotonic() + 5

        self.updateLights()

    def logSetpointChange(self, force=False):
        with self.setpoint_lock:
            if self.setpoint_log_time is None:
                return

            if not force and monotonic() < self.setpoint_log_time:
                return

            previous_setpoint = self.previous_setpoint
            current_setpoint = self.setPoint

            self.previous_setpoint = None
            self.setpoint_log_time = None

        if previous_setpoint != current_setpoint:
            self.logEvent(
                "SETPOINT_CHANGE",
                f"{previous_setpoint}°F to {current_setpoint}°F"
            )

    def updateLights(self):
        redLight.off()
        blueLight.off()

        if self.current_state.id == 'on':
            redLight.on()

            if self.solar_controller.baffle_position > 0:
                blueLight.on()

    def updateTemperatureHistory(self):
        timestamp = datetime.now(timezone.utc)

        indoor_temperature = indoor_sensor.get_fahrenheit()
        self.checkSensorStatus("indoor", indoor_temperature)

        chamber_temperature = chamber_sensor.get_fahrenheit()
        self.checkSensorStatus("chamber", chamber_temperature)

        outdoor_temperature = outdoor_sensor.get_fahrenheit()
        self.checkSensorStatus("outdoor", outdoor_temperature)

        record = self.temperature_aggregator.process_readings(
            timestamp,
            indoor_temperature,
            chamber_temperature,
            outdoor_temperature
        )

        if record is not None:
            self.pending_temperature_records.append(record)

        self.saveTemperatureRecords()

        return indoor_temperature, chamber_temperature

    def saveTemperatureRecords(self):
        if self.database_manager is None:
            self.initializeDatabase()

        if self.database_manager is None:
            return
        
        while self.pending_temperature_records:
            try:
                self.database_manager.insert_temperature_record(
                    self.pending_temperature_records[0]
                )
            except sqlite3.Error as error:
                print(f"Temperature database error: {error}")
                return

            self.pending_temperature_records.pop(0)

    def logEvent(self, event_type, description):
        if self.database_manager is None:
            return
        
        timestamp = datetime.now(timezone.utc).isoformat()

        try:
            self.database_manager.insert_event(
                timestamp, event_type, description
            )
        except sqlite3.Error as error:
            print(f"Event logging error: {error}")

    def logBaffleChange(self, previous_position, current_position):
        if LOG_BAFFLE_MOVEMENTS and previous_position != current_position:
            self.logEvent(
                "BAFFLE_CHANGE",
                f"{previous_position}% to {current_position}%"
            )

    def updateSolarControl(self, indoor_temperature, chamber_temperature):
        previous_position = self.solar_controller.baffle_position
        if not self.solar_schedule.is_operating_time():
            self.solar_controller.update(
                enabled=False,
                indoor_temp=None,
                chamber_temp=None,
                setpoint=self.setPoint
            )
            self.failure_tracker.reset()
            self.updateLights()
            self.logBaffleChange(previous_position, 0)
            return 0

        if indoor_temperature is None or chamber_temperature is None:
            if not self.failure_tracker.record_failure():
                return self.solar_controller.baffle_position

            position = self.solar_controller.update(
                enabled=False,
                indoor_temp=None,
                chamber_temp=None,
                setpoint=self.setPoint
            )
            self.updateLights()

            if self.failure_tracker.consecutive_failures == 3:
                self.logEvent(
                    "SAFETY",
                    "Baffles closed after three consecutive sensor failures"
                )

            self.logBaffleChange(previous_position, position)
            return position

        self.failure_tracker.reset()

        position = self.solar_controller.update(
            enabled=self.current_state.id == "on",
            indoor_temp=indoor_temperature,
            chamber_temp=chamber_temperature,
            setpoint=self.setPoint
        )

        self.updateLights()

        if DEBUG:
            print(f"Solar baffle position: {position}%")

        self.logBaffleChange(previous_position, position)
        return position

    def run(self):
        self.logEvent("SYSTEM", "Application started")
        self.display_thread = Thread(target=self.manageMyDisplay)
        self.display_thread.start()

    def shutdown(self):
        self.endDisplay = True
        self.display_thread.join()

        self.solar_controller.update(
            enabled=False,
            indoor_temp=None,
            chamber_temp=None,
            setpoint=self.setPoint
        )

        redLight.off()
        blueLight.off()

        self.logSetpointChange(force=True)

        record = self.temperature_aggregator.finalize_period()

        if record is not None:
            self.pending_temperature_records.append(record)

        self.saveTemperatureRecords()

        if self.pending_temperature_records:
            print("Warning: Unsaved temperature records remain.")

        self.logEvent("SYSTEM", "Application stopped")
    
    def setupSerialOutput(self):
        temperature = indoor_sensor.get_fahrenheit()

        if temperature is None:
            return f"{self.current_state.id}, ERROR, {self.setPoint}\n"

        return f"{self.current_state.id},{floor(temperature)},{self.setPoint}\n"
    
    endDisplay = False

    def manageMyDisplay(self):
        """Manage LCD updates, solar control intervals, and serial reporting."""
        next_sample_time = monotonic() + 60
        altCounter = 1
        while not self.endDisplay:
            if(DEBUG):
                print("Processing Display Info...")
           
            current_time = datetime.now()
    
            lcd_line_1 = datetime.now().strftime('%b %d  %H:%M:%S\n')
    
            if(altCounter < 6):
                temperature = indoor_sensor.get_fahrenheit()

                if temperature is None:
                    lcd_line_2 = "Sensor Error\n"
                else:
                    lcd_line_2 = f"Temp:{floor(temperature)}F\n"
                altCounter += 1

            else:
                lcd_line_2 = f"Solar:{self.current_state.id.upper()} {self.setPoint}F\n"
    
                altCounter = altCounter + 1
                if(altCounter >= 11):
                    self.updateLights()
                    altCounter = 1
    
            screen.updateScreen(lcd_line_1 + lcd_line_2)
    
            # Evaluate solar control and report status every 60 seconds.
            if monotonic() >= next_sample_time:
                indoor_temperature, chamber_temperature = (
                    self.updateTemperatureHistory()
                )

                if self.current_state.id == "on":
                    self.updateSolarControl(
                        indoor_temperature,
                        chamber_temperature
                    )

                ser.write(self.setupSerialOutput().encode("utf-8"))
                next_sample_time += 60

            self.logSetpointChange()
            sleep(1)

        screen.cleanupDisplay()


tsm = TemperatureMachine()
tsm.run()

greenButton = Button(24, bounce_time=0.1)
greenButton.when_pressed = tsm.processTempStateButton

redButton = Button(25, bounce_time=0.1)
redButton.when_pressed = tsm.processTempIncButton

blueButton = Button(12, bounce_time=0.1)
blueButton.when_pressed = tsm.processTempDecButton

try:
    while True:
        sleep(30)

except KeyboardInterrupt:
    print("Cleaning up. Exiting...")

finally:
    greenButton.close()
    redButton.close()
    blueButton.close()

    tsm.shutdown()
    ser.close()