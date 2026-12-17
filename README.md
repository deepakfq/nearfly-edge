<a href="https://nearfly.io/developers"><img src="art/banner.png" alt="NearFly Edge, made by Sttiz Technologies. The device speaks, your app hears it."></a>

<p align="center"><b><a href="https://nearfly.io/developers">See it move on nearfly.io/developers</a></b></p>

# NearFly Edge

Readings from a device to your computers, encrypted, on one network or between two.

<img src="art/flow.svg" alt="A blood pressure monitor gives readings to a small computer running NearFly Edge, which sends them encrypted to the computer your app runs on">

NearFly Edge is a small program that runs beside your device: on the Linux computer next to a monitor, a scale, a sensor or a machine. Your program hands it a reading. Edge writes it to disk and delivers it to every paired computer, now or when that computer is back. On the other side, your app gets it from its own Edge.

Version 0.2.0, early. Built for Linux x64 (glibc 2.39: Ubuntu 24.04, Debian 13 or newer).

## Install

The program, on both computers:

```
curl -fLO https://github.com/deepakfq/nearfly-edge/releases/download/v0.2.0/nearfly-edge-linux-x64
curl -fLO https://github.com/deepakfq/nearfly-edge/releases/download/v0.2.0/nearfly-edge-linux-x64.sha256
sha256sum -c nearfly-edge-linux-x64.sha256 && sudo install -m 755 nearfly-edge-linux-x64 /usr/local/bin/nearfly-edge
```

The kits, from this repository (they are not on PyPI or npm yet):

```
git clone https://github.com/deepakfq/nearfly-edge
pip install ./nearfly-edge/python      # in a virtual environment
npm install ./nearfly-edge/js          # in your project
```

## Start

On both computers, on the same network:

```
nearfly-edge run
```

Then, in a second terminal on both:

```
nearfly-edge pair
```

Both show the same six digits. Say yes on both. That is done once.

Try it without any code: `nearfly-edge watch` on one, `nearfly-edge send temperature 21.5` on the other.

## Two networks

<img src="art/anywhere.svg" alt="Locked readings go from a small computer through a mailbox to another computer">

When the two computers are not on one network, readings go through a mailbox at Sttiz. Each one is locked for the other computer and signed before it leaves, and opened only where it arrives. The mailbox keeps it until it is fetched, also for days, and cannot look inside. It does see which computer writes to which, when, and how large a message is.

<img src="art/key.png" width="150" align="right" alt="">

Each computer needs a **NearFly key**. Make one at [developers.sttiz.com](https://developers.sttiz.com/keys#nearfly), under API keys, NearFly Edge. A key may send, read or both. It opens the mailbox and never your Sttiz account, it belongs to the first computer that uses it, and it stops at once when you cancel it.

```
nearfly-edge cloud nfe_YOUR_KEY      # on both, each with its own key
nearfly-edge code                    # shows the code of this computer
nearfly-edge pair CODE_OF_THE_OTHER  # on both, each with the other one's code
```

The code stands for the computer's identity, so the mailbox cannot hand you a wrong one. Read it to the other person over a call, or send it in a chat you trust. On one network nothing changes: paired computers there still talk directly, with no key.

From a program: `edge.use_key(key)`, `edge.cloud()` and `edge.pair_code(code)` in Python, `useKey`, `cloud` and `pairCode` in JavaScript.

## Python (3.9 or newer, nothing else needed)

```python
from nearfly_edge import NearFlyEdge

edge = NearFlyEdge()
edge.send("temperature", {"value": 21.5, "unit": "C"})

for r in edge.watch("temperature"):
    print(r["value"], r.get("from"))
```

## JavaScript (Node 18 or newer)

```js
import { NearFlyEdge } from '@nearfly/edge';

const edge = await NearFlyEdge.connect();
await edge.send('temperature', { value: 21.5, unit: 'C' });

for await (const r of edge.watch({ stream: 'temperature' })) console.log(r.value, r.from);
```

Both kits have the same calls: `send`, `send_many` / `sendMany` (up to 500 at once), `readings`, `watch`, `events`, `devices`, `forget`, and pairing.

## What you can count on

- `send` returns after the reading is on disk. A restart or a lost network does not lose it.
- A reading counts as delivered only after the other side has written it to its disk.
- Give a reading your own `id` and sending it twice keeps it once.
- Between two networks a reading still arrives once and in order, also when the other computer was switched off meanwhile.
- `watch` goes on by itself after a break. After a restart of your own program, pass `after` with the last `seq` you handled, and none is missed.

## A blood pressure monitor

```
pip install "./nearfly-edge/python[bluetooth]"
nearfly-blood-pressure          # or --try, for one made-up reading marked as a test
```

For monitors that follow the Bluetooth standard (Blood Pressure Service, 0x1810). It passes on what the monitor reports, unchanged: systolic, diastolic, mean, pulse, unit, and the monitor's own clock and status bits.

It has been tested with made-up measurements in the standard's format, not yet with a real monitor. NearFly Edge is not a medical device. Do not use it for alarms, diagnosis or emergencies.

## Without a kit

Edge listens on `http://127.0.0.1:47800`, for programs on the same computer only. Send the token (`nearfly-edge token`) as `Authorization: Bearer …`.

| | |
|---|---|
| `GET /v1/status` | name, id, version |
| `POST /v1/readings` | `{stream, value, at?, id?}` or a list of them |
| `GET /v1/readings?stream=&after=&limit=` | what is kept here |
| `GET /v1/events?stream=&after=` | server-sent events: `reading`, `delivered`, `paired` and more |
| `GET /v1/devices`, `DELETE /v1/devices/{id}` | paired and nearby, end a pairing |
| `POST /v1/pairing/open` `{seconds}` | let another device ask |
| `POST /v1/pairing` `{device}` | ask another device |
| `GET /v1/pairing`, `POST /v1/pairing/{id}` `{same: true}` | the digits, and the person's answer |
| `GET /v1/cloud`, `POST /v1/cloud` `{key}`, `DELETE /v1/cloud` | the NearFly key of this computer, and its code |
| `POST /v1/pairing/code` `{code}` | pair with a computer on another network |

Show the digits to a person and let the person answer. They are what keeps a stranger out. A device that has not opened pairing turns every request down.

## Limits today

- On one network, devices find each other by multicast (239.255.77.7, port 47777), which needs a default route, so a fully isolated network without a gateway does not work yet.
- Between two networks, a NearFly key and the internet are needed, and one message carries up to 180 KB of readings.
- Between two Edge programs the line is protected with X25519 and ML-KEM-768 together. What lies on disk is readable by the user who runs Edge: encrypt the disk if the readings are private.
- Edge does not talk to the NearFly phone and desktop apps yet.

## About

<a href="https://sttiz.com"><img src="art/sttiz.png" width="96" alt="Sttiz Technologies"></a>

NearFly Edge is made by [Sttiz Technologies](https://sttiz.com), the makers of [NearFly](https://nearfly.io). Questions and faults: open an issue here.

This repository holds the kits, the guide and the ready program. The source of the program itself is not published.

© 2026 Sttiz Technologies. A licence for the kits will be added here. The open-source parts inside the program are listed in [THIRD-PARTY.md](THIRD-PARTY.md).
