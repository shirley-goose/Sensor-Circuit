# 🕹️ POP: Quick Command Game Project
![image](https://github.com/shirley-goose/Sensor-Circuit/blob/main/src/IMG_3100.jpeg)
## Project Overview
This project implements a fast-paced reaction game built around the **Seed Studio XIAO ESP32** microcontroller. The objective is for the player to perform the correct physical action in response to randomly generated commands within a strict time limit. The game uses a state machine structure, integrating `SSD1306 128x64 OLED screen`, `ADXL345 Accelerometer`, `Rotary Encoder`, `LiPo Battery`, `NeoPixel LEDs`, and `On/Off Switch` to create a tense and interactive experience.

## Gameplay and Rules
### Core Commands
The game features four distinct action commands the player must execute within the allotted time:

| Command | Action Description | Corresponding Hardware |
| :---: | :--- | :--- |
| **PUSH IT!** | Press the rotary encoder button once. | Encoder Button |
| **PUSH TWICE!** | Quickly double-press the rotary encoder button within 1.0 second. | Encoder Button |
| **ROTATE IT!** | Quickly rotate the rotary encoder (in any direction). | Encoder A/B Phases |
| **SHAKE IT!** | Vigorously shake the device. | ADXL345 Accelerometer |

### Difficulty and Time Rules
- **Difficulty Selection**: At the start of the game, the player selects the difficulty using the rotary encoder: **EASY, MEDIUM, or HARD**.

- **Time Decrement**: The game starts at Level 1 with a **10.0 second time limit**. The time limit **decreases by 0.7 seconds** with each level completed, down to a minimum of 3.0 seconds at Level 10.

- **Failure Conditions**:

    - Timeout before completing the required action.

    - Performing the wrong action (e.g., rotating when PUSH is required).

## Hardware Components and Wiring
The project leverages the power of the `XIAO ESP32`, connecting all peripherals via the I2C bus and GPIO pins.

### Core Hardware List
- Microcontroller: Seeed Studio XIAO ESP32

- Display: 0.96" I2C OLED (SSD1306)

- Input Device 1: Mechanical Rotary Encoder

- Input Device 2/Sensor: ADXL345 Three-Axis Accelerometer

- Feedback Device: NeoPixel ED

- Power: External Battery

- Switch

### Pin Mapping

| Component | Function | ESP32C3 Pin | Notes |
| :--- | :--- | :---: | :--- |
| **OLED/ADXL345** | SDA (Data) | **D4** | Shared I2C Bus |
| **OLED/ADXL345** | SCL (Clock) | **D5** | Shared I2C Bus |
| **NeoPixel LED** | DATA | **D3** | |
| **Rotary Encoder** | A Phase (CLK) | **D10** | |
| **Rotary Encoder** | B Phase (DT) | **D9** | |
| **Rotary Encoder** | Button (SW) | **D8** | Pull-Up Input |

## Enclosure Design
I wanted it to be a game box that users can easily hold in hand, so I designed the size to be cute. Initially, I used 3D printing, but found that the rotary encoder is so hard to be fixed with 3D printing materials. I can only change to laser cut and plywood. I used the box template from `boxes.hackerspace`, and cut out a box with open lid. All the outlets for hardware are placed in the front, and there's separation in the middle for fixing the ESP32. At the end, I grinded out a personalized pattern on the top to show that this enclosure is designed by me!

## Software Libraries
### Key Library Dependencies
The project relies on the following CircuitPython libraries:

- `adafruit_adxl34x`

- `adafruit_displayio_ssd1306`

- `adafruit_display_text`

- `neopixel`

- `busio`

- `digitalio`

- `terminalio`

- `i2cdisplaybus`

- `rotary_encoder` (Custom library)
