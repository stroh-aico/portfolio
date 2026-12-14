# Portfolio content

Media paths are relative to `_clean/` (the metadata-free copies; publish only these).

## combat-beetle-bot

title: The Iron Titan: Combat Beetle Bot

summary: A sub-3-pound combat robot my team of 3 built, which set the class speed-and-agility record.

problem: A class project for ME 2505 in my sophomore year of mechanical engineering: design, build and test a combat robot under 3 pounds to compete against other teams in speed, agility, acceleration, push and combat tests. Our goal was a robot that was quick, agile and very easy to maneuver. The hardest challenge was fitting everything inside a 3D printed chassis while staying under the weight limit, with relatively heavy batteries and motors. We were strategic about materials, infill, wall loops and other print settings, and careful about wheel thickness and how to protect the wheels.

role: Project lead on a team of 3. I designed the chassis, wheels, motor assemblies and other parts in SolidWorks and 3D printed them in PLA, using melted-in heat inserts for stronger joints so parts stayed serviceable and replaceable. My two teammates handled the sheet metal protection, wheel protection and wheel grip, and machined the metal parts.

tools: SolidWorks, 3D printing (PLA), heat-set inserts, 2 brushless DC motors, 2 ESCs, receiver and remote control, eight 1.5 V AA batteries and a battery holder, boost converter, sheet metal.

result: Set the class record on the speed and agility course at 8.5 seconds, about 5 seconds ahead of the second-best time. Final weight 2.996 lb, under the 3 lb limit. In the final battle it got 2 kills before it was destroyed by the arena's lawnmower-blade obstacle.

evidence:
- number: "8.5 seconds" (class record, speed and agility course)
  self_reported: true
- number: "about 5 seconds" (lead over the second-best time)
  self_reported: true
- number: "2.996 lb" (final weight)
  self_reported: true
- number: "3 lb" (competition weight limit)
  self_reported: true
- number: "2 kills" (final battle)
  self_reported: true

media:
- file: combat-beetle-bot/assembled-wedge.jpg
  alt: The assembled Iron Titan with a blue chassis, white lid and toothed front wedge.
- file: combat-beetle-bot/assembled-top.jpg
  alt: Top view of the Iron Titan showing its two side wheels and front wedge.
- file: combat-beetle-bot/lid-closeup.jpg
  alt: Close-up of the white lid engraved with "The Iron Titan".
- file: combat-beetle-bot/internals-top.jpg
  alt: Open chassis seen from above with two motors, receiver, ESCs and AA batteries.
- file: combat-beetle-bot/internals-angled.jpg
  alt: Angled view of the open chassis showing the motor mounts and wiring.
- file: combat-beetle-bot/course-run.mp4
  alt: The robot weaving between orange cones on the course.
  poster: combat-beetle-bot/course-run-poster.jpg
- file: combat-beetle-bot/drive-hallway.mp4
  alt: The robot driving quickly across a hallway floor.
  poster: combat-beetle-bot/drive-hallway-poster.jpg

approved: yes

## aquaponics

title: Aquaponics System with Health Monitoring

summary: Basil growing above a fish tank, watched over by sensors, lights and a website I built.

problem: A personal project: grow basil above a fish tank (4 minnows, 4 basil plants, two per pot) and keep an eye on the health of the ecosystem. A Raspberry Pi and an ESP32 read the sensors and camera, run a small rules-based AI model, and send updates to a website I made, with daily suggestions on how to keep optimizing the ecosystem. LED lights, added later, show colors for the system's health and change with the time of day. The hardest challenge was the Raspberry Pi Zero 2 W, which kept changing its IP address and slipping off the network. After a lot of troubleshooting, a fixed IP address made it stable.

role: My own project. I designed the plant pots, electronics box, sensor holders and supply holder in SolidWorks and printed them at home, and designed and soldered the electronics harness from scratch. I built the firmware, the rules-based AI model, the tracking website and the backend with Claude Code and Codex.

tools: Raspberry Pi Zero 2 W, Raspberry Pi camera, ESP32, light, water temperature, humidity and air temperature, and pH sensors, 18650 battery, 5 V boost converter, SolidWorks, Adventurer 5M Pro 3D printer, aquarium and supplies, Claude Code, Codex.

result: Built in about 30 days and still running, with the basil and fish flourishing. The electronics harness needs occasional maintenance when something breaks, which is usually easy to fix.

evidence:
- number: "about 30 days" (build time)
  self_reported: true

media:
- file: aquaponics/system-day.jpg
  alt: Fish tank with two 3D printed basil planters on top, sensors and an orange LED strip.
- file: aquaponics/system-lights.jpg
  alt: The aquaponics tank with its LED strip glowing in rainbow colors.
- file: aquaponics/electronics-box.jpg
  alt: Open electronics box with a Raspberry Pi Zero 2 W, an ESP32 board and soldered wiring.
- file: aquaponics/full-system.mp4
  alt: The whole aquaponics system with fish tank and basil planters.
  poster: aquaponics/full-system-poster.jpg
- file: aquaponics/planter-closeup.mp4
  alt: Close view of a basil planter and the water below it.
  poster: aquaponics/planter-closeup-poster.jpg

approved: yes

## iron-man-gauntlet

title: Iron Man Gauntlet Prop

summary: A wearable red and gold gauntlet with lights that react to motion and darkness.

problem: A personal project: build a movie-realistic Iron Man gauntlet prop with working lights. The hardest challenge was getting all of the pieces to snap into place, since all of the joints are purely friction fit. It took changing the scale and tolerances, and I reprinted 2 iterations of the gauntlet before it was sized correctly. Fitting all of the pieces on one build plate, so they were all at the same scale, took planning.

role: My own project. I started from a custom gauntlet 3D model I found online, then scaled it to my arm, sliced it and printed every piece on my home 3D printer. I built and soldered the electronics harness from scratch, assembled everything, and painted it red and gold. I worked with Claude Code to build all of the code the system runs on.

tools: 3D printing, Arduino Nano, 5 V boost converter, three 10-LED WS2818 strips, LED panel in the palm, motion sensor, light sensor, 18650 battery, resistors, capacitors, switch, soldering, paint, Claude Code.

result: A wearable red and gold gauntlet, built in about a week. A switch powers the whole system. The lights shine brighter when the motion sensor detects movement, for movie realism, and the light sensor brightens them in the dark and dims them in the light to save battery.

evidence:
- number: "about a week" (build time)
  self_reported: true

media:
- file: iron-man-gauntlet/worn-lit.jpg
  alt: The finished gauntlet worn on a hand, with the palm light glowing.
- file: iron-man-gauntlet/painted-palm-electronics.jpg
  alt: Red painted gauntlet with a lit palm and exposed electronics on the forearm.
- file: iron-man-gauntlet/painted-forearm-lights.jpg
  alt: Back of the red and gold gauntlet with three blue LED strips on the forearm.
- file: iron-man-gauntlet/lit-black.jpg
  alt: Unpainted gauntlet with a lit palm and the electronics wired up on a workbench.
- file: iron-man-gauntlet/unpainted-top.jpg
  alt: Unpainted black and white printed gauntlet pieces assembled on a workbench.
- file: iron-man-gauntlet/bench-test.mp4
  alt: Bench test of the electronics lighting a square LED panel.
  poster: iron-man-gauntlet/bench-test-poster.jpg

approved: yes

## neopixel-lightsaber

title: Custom NeoPixel Lightsaber

summary: My first engineering project: a custom lightsaber with 288 LEDs that I designed, built and programmed solo.

problem: My first engineering project: build a movie-realistic custom NeoPixel lightsaber, working across 3D printing, electronics, soldering, programming, microcontrollers, assembly and testing. The hardest challenge by far was fitting all of the electronics inside a hilt with a 1.6 inch inner diameter. It took almost 4 iterations of the hilt design, trying different wall thicknesses and ways of fitting everything inside, including bundling the wires. The final hilt balances strength with a relatively open inside.

role: Entirely solo. I designed the hilt in SolidWorks and 3D printed it on my home 3D printer, built and soldered the electronics, and programmed the lights in the Arduino IDE. I sized the tolerances so the blade slides into the hilt as a friction fit and stays in no matter how hard you swing it.

tools: SolidWorks, 3D printing, Arduino Nano, Arduino IDE, 5 V boost converter, 18650 battery, two 144-LED WS2818 strips, motion sensor, two switches, resistors, capacitors, soldering.

result: A fully programmable, movie-realistic lightsaber with 288 LEDs in the blade. It can light up in any color, has movie effects like Sith mode and glow, and uses the motion sensor for clash and swing detection. The blade gets pretty bright.

evidence:
- number: "288 LEDs" (two 144-LED strips)
  self_reported: true

media:
- file: neopixel-lightsaber/desk-red.jpg
  alt: The lightsaber standing on a desk with its blade lit red.
- file: neopixel-lightsaber/desk-blue.jpg
  alt: The lightsaber standing on a desk with its blade lit blue.
- file: neopixel-lightsaber/night-blue.jpg
  alt: A person holding the blue lightsaber outdoors at night.
- file: neopixel-lightsaber/night-green.jpg
  alt: A person holding the green lightsaber outdoors, lighting up the grass.
- file: neopixel-lightsaber/swing.mp4
  alt: The red lightsaber igniting and being swung outdoors at night.
  poster: neopixel-lightsaber/swing-poster.jpg
- file: neopixel-lightsaber/ignition.mp4
  alt: The red lightsaber blade igniting outdoors at night.
  poster: neopixel-lightsaber/ignition-poster.jpg

approved: yes

## software

### quant-ml-bot

title: Quant ML Bot

summary: A trading research system built to catch backtest mistakes before they touch money.

link: https://github.com/cstroh01/Quant-ML-Bot

problem: It is very easy to build a trading bot that looks brilliant in a backtest and is completely wrong. A model can peek at tomorrow's price, ignore trading costs, or try hundreds of ideas and report only the lucky one. I wanted to build a system that catches those mistakes before they ever touch money. It is a Python research framework that tests trading ideas honestly, paper trades unattended, and places small real orders behind a strict safety layer. The main deliverable is the machinery, not the returns.

role: I used AI coding agents heavily, and managing them well became one of the biggest skills of the project. I wrote a constitution of rules that no change is allowed to break, wrote each piece of work as a numbered spec before any code, put changes through pull requests with tests, and kept the decisions about real money to myself.

tools: Python, pandas, NumPy, SciPy, scikit-learn, statsmodels, matplotlib, yfinance, Tiingo, Alpaca, an unofficial Fidelity library, FastAPI, React, TypeScript, Vite, pytest, Vitest, mutation testing, SQLite, GitHub Actions, cron-job.org, Claude Code, Codex, GitHub, GitKraken, spec-driven development.

result: The research came back negative. I preregistered 15 strategy configurations across 25 ETFs, and none passed my statistical bar. The best one had a Sharpe ratio of 0.17, compared to 0.34 for equal-weight buy-and-hold and 0.09 on average for its random baseline. I published the failure anyway, because a test that can't fail isn't a test. The system works end to end: it first traded real money on November 18, 2026, using a simple monthly allocation across eight ETFs with a $200 cap that claims no edge. Over 50 numbered specs, over 300 merged pull requests and over 3,500 passing tests. My biggest lesson: set a fixed scope and a clear definition of done before building. This project is for research and learning. It is not investment advice.

evidence:
- number: "15 configurations, 25 ETFs, Sharpe 0.17 / 0.34 / 0.09"
  source: https://github.com/cstroh01/Quant-ML-Bot/blob/main/docs/implementation/spec-058/results-20261016.md
- number: "November 18, 2026 first trade"
  source: https://github.com/cstroh01/Quant-ML-Bot/blob/main/.specify/specs/069-fidelity-fill-observation/spec.md
- number: "$200 cap, eight ETFs"
  source: https://github.com/cstroh01/Quant-ML-Bot/blob/main/README.md
- number: "over 50 specs, over 300 merged pull requests, over 3,500 passing tests"
  source: https://github.com/cstroh01/Quant-ML-Bot (specs folder, closed pull requests, docs/STATE.md)

media: none

approved: yes

## contact

email:
- camdenstroh12@gmail.com
- cstroh01@villanova.edu
linkedin: https://www.linkedin.com/in/camdenstroh
github: https://github.com/cstroh01
resume: resume.pdf (inbox root; public copy, phone removed)

approved: yes
