---
title: Aquaponics System with Health Monitoring
summary: Basil growing above a fish tank, watched over by sensors, lights and a website I built.
card_photo: aquaponics/system-day.jpg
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
self_reported: true
approved: true
---
