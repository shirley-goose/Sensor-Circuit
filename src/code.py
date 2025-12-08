import board
import time
import random
import digitalio
import neopixel
import busio
import adafruit_adxl34x
from rotary_encoder import RotaryEncoder 
import displayio
import terminalio
from adafruit_display_text import label
import i2cdisplaybus
import adafruit_displayio_ssd1306
import math

# --- Configuration Parameters ---
SHAKE_THRESHOLD = 20.0  
ACCEL_HISTORY_SIZE = 10 
ROTATION_THRESHOLD = 1  
CHECK_WINDOW_TIME = 0.5 
# 🚨 Fix: adjust PUSH TWICE time window to 1.0s
PUSH_TWICE_WINDOW = 1.0 

# --- Hardware Pin Definitions ---
I2C_SDA = board.D4 
I2C_SCL = board.D5 
NEOPIXEL_PIN = board.D3 
ENCODER_A = board.D10
ENCODER_B = board.D9
ENCODER_BUTTON = board.D8

# --- Hardware Objects Initialization ---
displayio.release_displays()
i2c = busio.I2C(I2C_SCL, I2C_SDA)
# Confirm OLED address 0x3C
display_bus = i2cdisplaybus.I2CDisplayBus(i2c, device_address=0x3C) 
display = adafruit_displayio_ssd1306.SSD1306(display_bus, width=128, height=64)

main_group = displayio.Group()
display.root_group = main_group

accelerometer = adafruit_adxl34x.ADXL345(i2c)

encoder = RotaryEncoder(ENCODER_A, ENCODER_B, debounce_ms=3, pulses_per_detent=3)
last_encoder_position = encoder.position 

button = digitalio.DigitalInOut(ENCODER_BUTTON)
button.direction = digitalio.Direction.INPUT
button.pull = digitalio.Pull.UP 

pixels = neopixel.NeoPixel(NEOPIXEL_PIN, 1, brightness=0.3, auto_write=False)


# --- Game States and Variables ---
class GameState:
    INITIALIZATION = 0
    MENU_SELECT = 1
    GAME_START = 2
    WAITING_FOR_COMMAND = 3
    COMMAND_SUCCESS = 4
    GAME_OVER = 5
    GAME_WIN = 6
    ERROR_FEEDBACK = 7 

# 🚨 Must initialize before the main loop
current_state = GameState.INITIALIZATION 
COMMANDS = ["PUSH IT!", "PUSH TWICE!", "ROTATE IT!", "SHAKE IT!"] 

DIFFICULTIES = {
    "EASY": {"actions_per_level": 1, "start_time": 10.0},
    "MEDIUM": {"actions_per_level": 2, "start_time": 10.0},
    "HARD": {"actions_per_level": 3, "start_time": 10.0}
}
difficulty_names = list(DIFFICULTIES.keys())
current_difficulty_index = 0
current_difficulty = ""
current_level = 0
time_limit = 0.0

# Global variables needed for action detection
button_pressed_flag = False 
last_push_time = 0.0
pending_push_twice_fail = False 
last_turn_check_time = time.monotonic()
accel_history = [(0, 0, 0)] * ACCEL_HISTORY_SIZE 
history_index = 0

command_sequence = []
current_command_index = 0
command_start_time = 0.0

# UI variables
difficulty_labels = []
game_labels = displayio.Group()


# --- Helper Functions ---

def clear_group(group):
    while len(group) > 0:
        group.pop()

def wheel(pos):
    if pos < 0 or pos > 255: r = g = b = 0
    elif pos < 85: r = int(pos * 3); g = int(255 - pos * 3); b = 0
    elif pos < 170: pos -= 85; r = int(255 - pos * 3); g = 0; b = int(pos * 3)
    else: pos -= 170; r = 0; g = int(pos * 3); b = int(255 - pos * 3)
    return (r, g, b)

def calculate_time_limit(level, start_time):
    TIME_DECREMENT = 0.7
    MIN_TIME_LIMIT = 3.0
    new_time = start_time - (TIME_DECREMENT * (level - 1))
    return max(new_time, MIN_TIME_LIMIT)

def update_game_display(remaining_time, current_command):
    if len(game_labels) >= 3:
        game_labels[0].text = f"LEVEL: {current_level} ({current_difficulty[0]})" 
        game_labels[1].text = current_command
        game_labels[2].text = f"TIME: {remaining_time:.1f}s"
    
def update_time_neopixel(remaining_time, max_time):
    ratio = remaining_time / max_time
    if ratio > 0.5:
        r = int(255 * (1 - ratio)) * 2 
        g = 255
    else:
        r = 255
        g = int(255 * ratio) * 2 
    pixels.fill((r, g, 0))
    pixels.show()

# --- Action Detection Functions ---

def check_push_it():
    """Detect single button press (PUSH IT!)"""
    global button_pressed_flag, last_push_time
    encoder.update() 
    
    if not button.value:
        if not button_pressed_flag:
            button_pressed_flag = True
            
            if (time.monotonic() - last_push_time) > PUSH_TWICE_WINDOW:
                 return True 
                 
    if button.value:
        button_pressed_flag = False
        
    return False

def check_push_twice():
    """Detect double button press (PUSH TWICE!)"""
    global button_pressed_flag, last_push_time, pending_push_twice_fail
    encoder.update()

    current_time = time.monotonic()

    if not button.value:
        if not button_pressed_flag:
            button_pressed_flag = True
            
            # 1. Check if within double-press window
            if (current_time - last_push_time) < PUSH_TWICE_WINDOW and last_push_time != 0:
                last_push_time = 0 
                pending_push_twice_fail = False
                return True
            
            # 2. Record time of first press
            elif (current_time - last_push_time) >= PUSH_TWICE_WINDOW or last_push_time == 0:
                last_push_time = current_time 
                
    if button.value:
        button_pressed_flag = False
        
    # 3. Failure detection logic: if first press recorded but wait is too long
    if last_push_time != 0 and (current_time - last_push_time) > PUSH_TWICE_WINDOW:
        # First press occurred, but second press timed out
        pending_push_twice_fail = True
        last_push_time = 0 
        
    return False

def check_rotate_it():
    """Detect rotation in any direction (ROTATE IT!)"""
    global last_encoder_position, last_turn_check_time
    
    encoder.update() 
    current_position = encoder.position
    current_time = time.monotonic()
    
    position_delta_abs = abs(current_position - last_encoder_position)
    time_delta = current_time - last_turn_check_time
    
    if position_delta_abs > 0:
        if position_delta_abs >= ROTATION_THRESHOLD and time_delta <= CHECK_WINDOW_TIME:
            
            last_encoder_position = current_position
            last_turn_check_time = current_time
            return True
        
        if time_delta > CHECK_WINDOW_TIME:
             last_encoder_position = current_position
             last_turn_check_time = current_time
             
    return False

def check_shake_it():
    """Detect vigorous shaking (SHAKE IT!)"""
    x, y, z = accelerometer.acceleration
    accel_magnitude = math.sqrt(x**2 + y**2 + z**2)
    
    if accel_magnitude > SHAKE_THRESHOLD:
        time.sleep(0.5) 
        return True
    return False

def get_action_check_function(command_name):
    if command_name == "PUSH IT!": return check_push_it
    elif command_name == "PUSH TWICE!": return check_push_twice
    elif command_name == "ROTATE IT!": return check_rotate_it
    elif command_name == "SHAKE IT!": return check_shake_it
    return None

# --- State Functions ---

def state_initialization():
    global current_state, current_difficulty, last_encoder_position
    
    clear_group(main_group) 
    
    # Display welcome message
    welcome_text = label.Label(terminalio.FONT, text="WELCOME to POP", x=15, y=15, color=0xFFFFFF)
    push_to_start_label = label.Label(terminalio.FONT, text="PUSH to START", x=15, y=50, color=0xFFFF00)
    main_group.append(welcome_text)
    main_group.append(push_to_start_label)
    
    for i in range(256):
        pixels.fill(wheel(i))
        pixels.show()
        time.sleep(0.005)

    wait_index = 0
    
    while True:
        pixels.fill(wheel(wait_index % 256))
        pixels.show()
        wait_index += 1
        
        if check_push_it():
            current_difficulty = difficulty_names[0] 
            clear_group(main_group) 
            current_state = GameState.MENU_SELECT 
            return
            
        time.sleep(0.01) 


def state_menu_select():
    global current_state, current_difficulty_index, last_encoder_position, current_difficulty
    global difficulty_labels
    
    # 1. Element presence check and recovery mechanism
    expected_elements = len(difficulty_names) + 2

    if not difficulty_labels or len(main_group) != expected_elements:
        
        clear_group(main_group) 
        difficulty_labels.clear()
        
        main_group.append(label.Label(terminalio.FONT, text="SELECT DIFFICULTY:", x=5, y=5))
        
        for i, name in enumerate(difficulty_names):
            lbl = label.Label(terminalio.FONT, text=name, x=45, y=20 + i * 12, color=0xFFFFFF)
            difficulty_labels.append(lbl)
            main_group.append(lbl)
            
        main_group.append(label.Label(terminalio.FONT, text="PUSH to START", x=10, y=55))

        labels_updated = True
    else:
        labels_updated = False 
        
    # 2. Handle encoder rotation: switch difficulty (simple position diff)
    encoder.update()
    current_position = encoder.position
    
    if current_position != last_encoder_position:
        
        diff = current_position - last_encoder_position
        
        if abs(diff) > 0:
            if diff > 0:
                current_difficulty_index = (current_difficulty_index + 1) % len(difficulty_names)
            else:
                current_difficulty_index = (current_difficulty_index - 1 + len(difficulty_names)) % len(difficulty_names)
                
            last_encoder_position = current_position
            labels_updated = True 
        
    # 3. Update label colors and text
    if labels_updated:
        try:
            for i, lbl in enumerate(difficulty_labels):
                if i == current_difficulty_index:
                    lbl.color = 0xFFFF00
                    lbl.text = f">> {difficulty_names[i]}"
                else:
                    lbl.color = 0xFFFFFF
                    lbl.text = f"   {difficulty_names[i]}"
        except Exception as e:
            print(f"ERROR: Menu Label update failed: {e}. Forcing re-create.")
            difficulty_labels.clear() 

    # 4. Handle encoder button: confirm selection
    if check_push_it():
        current_difficulty = difficulty_names[current_difficulty_index]
        clear_group(main_group) 
        difficulty_labels = [] 
        current_state = GameState.GAME_START
        return


def state_game_start():
    global current_state, current_level, time_limit, last_encoder_position
    
    current_level = 1
    
    encoder.reset() 
    last_encoder_position = encoder.position
    
    time_limit = DIFFICULTIES[current_difficulty]["start_time"]

    clear_group(main_group)
    level_label = label.Label(terminalio.FONT, text=f"Level {current_level}", x=30, y=10)
    ready_label = label.Label(terminalio.FONT, text="GET READY!", x=15, y=30)
    main_group.append(level_label)
    main_group.append(ready_label)
    
    print("Countdown finished. Transitioning to WAITING_FOR_COMMAND.")
    for _ in range(5):
        pixels.fill((0, 50, 0))
        pixels.show()
        time.sleep(0.5)
        pixels.fill(0)
        pixels.show()
        time.sleep(0.5)
        
    clear_group(main_group)
    current_state = GameState.WAITING_FOR_COMMAND


def state_waiting_for_command():
    global current_state, command_sequence, command_start_time
    global current_level, time_limit, current_command_index
    
    current_difficulty_data = DIFFICULTIES[current_difficulty]
    actions_needed = current_difficulty_data["actions_per_level"]

    # --- 1. UI Initialization ---
    clear_group(main_group)
    if len(game_labels) == 0:
        game_labels.append(label.Label(terminalio.FONT, text="", x=0, y=5))      
        game_labels.append(label.Label(terminalio.FONT, text="", x=25, y=30, scale=2)) 
        game_labels.append(label.Label(terminalio.FONT, text="", x=0, y=55))     
    main_group.append(game_labels)

    # --- 2. First entry to level: generate command sequence ---
    if not command_sequence:
        print("DEBUG: WAITING_FOR_COMMAND - Generating new sequence.")
        
        command_sequence = []
        for _ in range(actions_needed):
            command_sequence.append(random.choice(COMMANDS))
            
        current_command_index = 0
        start_time_base = current_difficulty_data["start_time"]
        time_limit = calculate_time_limit(current_level, start_time_base)
        
        print(f"Level {current_level} ({current_difficulty}): {command_sequence}, Time: {time_limit:.2f}s")
        
    # --- 3. Get current command to execute ---
    current_command = command_sequence[current_command_index]
    check_action = get_action_check_function(current_command)
    
    # 4. Start timer
    command_start_time = time.monotonic()
    
    # 5. Reset rotation detection baseline
    global last_encoder_position
    encoder.update()
    last_encoder_position = encoder.position

    # --- 6. Internal loop ---
    while current_state == GameState.WAITING_FOR_COMMAND:
        
        elapsed = time.monotonic() - command_start_time
        remaining = time_limit - elapsed
        
        encoder.update() 
        
        # 🚨 Check PUSH TWICE timeout failure flag
        global pending_push_twice_fail
        if pending_push_twice_fail:
            current_state = GameState.ERROR_FEEDBACK 
            pending_push_twice_fail = False 
            return
        
        if remaining <= 0:
            current_state = GameState.ERROR_FEEDBACK # Timeout should also show FAIL
            print("Time's up!")
            return
            
        if check_action():
            current_state = GameState.COMMAND_SUCCESS
            print(f"Command '{current_command}' SUCCESS!'")
            return
            
        # Error detection logic (all incorrect inputs lead to ERROR_FEEDBACK)

        # 1. Wrong action: single push
        if current_command not in ["PUSH IT!", "PUSH TWICE!"] and check_push_it():
            current_state = GameState.ERROR_FEEDBACK 
            print("Wrong action: PUSH IT!")
            return
        
        # 2. Wrong action: double push
        if current_command != "PUSH TWICE!" and check_push_twice():
            current_state = GameState.ERROR_FEEDBACK 
            print("Wrong action: PUSH TWICE!")
            return
        
        # 3. Wrong action: rotation
        if current_command != "ROTATE IT!" and check_rotate_it():
            current_state = GameState.ERROR_FEEDBACK 
            print("Wrong action: ROTATE IT!")
            return
        
        # 4. Wrong action: shake
        if current_command != "SHAKE IT!" and check_shake_it():
            current_state = GameState.ERROR_FEEDBACK 
            print("Wrong action: SHAKE IT!")
            return
        
        update_game_display(remaining, current_command)
        update_time_neopixel(remaining, time_limit)
        
        time.sleep(0.005)


def state_command_success():
    global current_state, current_level, command_sequence, current_command_index
    
    pixels.fill((0, 0, 100))
    pixels.show()
    
    clear_group(main_group)
    success_label = label.Label(terminalio.FONT, text="PERFECT!", x=30, y=30, color=0x00FF00)
    main_group.append(success_label)
    
    time.sleep(0.5)
    
    current_command_index += 1
    
    if current_command_index >= len(command_sequence):
        if current_level >= 10:
            current_state = GameState.GAME_WIN
        else:
            current_level += 1
            command_sequence = [] 
            current_state = GameState.WAITING_FOR_COMMAND
    else:
        current_state = GameState.WAITING_FOR_COMMAND
        
    pixels.fill(0)
    pixels.show()

# ----------------------------------------------------
# State 7: ERROR_FEEDBACK (show FAIL screen)
# ----------------------------------------------------
def state_error_feedback():
    global current_state
    
    # NeoPixel red
    pixels.fill((150, 0, 0))
    pixels.show()
    
    clear_group(main_group)
    # 🚨 Fix: change color to white to ensure single-color displays show it
    fail_label = label.Label(terminalio.FONT, text="FAIL!", x=40, y=30, color=0xFFFFFF, scale=2) 
    main_group.append(fail_label)
    
    # Stay for 1.0 second
    time.sleep(1.0) 
    
    # Switch to GAME OVER
    current_state = GameState.GAME_OVER
    
def state_game_over():
    global current_state
    
    pixels.fill((100, 0, 0))
    pixels.show()
    
    clear_group(main_group)
    game_over_label = label.Label(terminalio.FONT, text="GAME OVER!", x=25, y=10, color=0xFF0000)
    level_label = label.Label(terminalio.FONT, text=f"LAST LEVEL: {current_level}", x=15, y=30) 
    restart_label = label.Label(terminalio.FONT, text="PUSH to Restart", x=15, y=50)
    
    main_group.append(game_over_label)
    main_group.append(level_label)
    main_group.append(restart_label)
    
    while current_state == GameState.GAME_OVER:
        if check_push_it():
            current_state = GameState.MENU_SELECT
            pixels.fill(0)
            pixels.show()
            clear_group(main_group)
            return
        time.sleep(0.01)


def state_game_win():
    global current_state
    
    for i in range(256):
        pixels.fill(wheel(i))
        pixels.show()
        time.sleep(0.005)
        
    clear_group(main_group)
    win_label = label.Label(terminalio.FONT, text="YOU WIN!!!", x=25, y=10, color=0xFFFF00)
    level_label = label.Label(terminalio.FONT, text=f"COMPLETED: {current_level} LEVELS", x=15, y=30) 
    restart_label = label.Label(terminalio.FONT, text="PUSH to Restart", x=15, y=50)

    main_group.append(win_label)
    main_group.append(level_label)
    main_group.append(restart_label)

    while current_state == GameState.GAME_WIN:
        if check_push_it():
            current_state = GameState.MENU_SELECT
            pixels.fill(0)
            pixels.show()
            clear_group(main_group)
            return
        time.sleep(0.01)

# --- Main Loop ---

while True:
    if current_state == GameState.INITIALIZATION:
        state_initialization()
        
    elif current_state == GameState.MENU_SELECT:
        state_menu_select()
        
    elif current_state == GameState.GAME_START:
        state_game_start()
        
    elif current_state == GameState.WAITING_FOR_COMMAND:
        state_waiting_for_command()
        
    elif current_state == GameState.COMMAND_SUCCESS:
        state_command_success()

    elif current_state == GameState.GAME_OVER:
        state_game_over()
        
    elif current_state == GameState.ERROR_FEEDBACK:
        state_error_feedback()
        
    elif current_state == GameState.GAME_WIN:
        state_game_win()
        
    time.sleep(0.01)
