# Kobra 3 LAN protocol (stock firmware)

Verified against a Kobra 3 Combo, firmware **2.4.6.7**, ACE Pro, LAN mode on, November 2026.
Sources: [rvanderp3/kobra-connect](https://github.com/rvanderp3/kobra-connect) (Apache-2.0),
[ianloic/anycubic-orca-plugin](https://github.com/ianloic/anycubic-orca-plugin) (AGPL-3.0; used as
documentation only, no code copied), plus probing this printer. Implementation: `kobra3/lan.py`.

## HTTP, port 18910

| Request | Notes |
|---|---|
| `GET /info` | No auth. JSON: `modelId` ("20024" = Kobra 3), `modelName`, `cn` (serial), `ctrlType` ("lan"/"cloud"), `ctrlInfoUrl`, `ip`, `token` (32 chars), `fileUploadurl` (`.../gcode_upload?s=<key>`, key changes per boot), `rtspUrl` (`http://ip:18088/flv`). Used for discovery. |
| `POST /ctrl?ts=<ms>&nonce=<6 alnum>&sign=<sign>&did=<32 hex>` | Empty body. `sign = md5(md5(token[:16]) + ts + nonce)`. Reply `data.info` = base64 AES-128-CBC ciphertext, key `token[16:32]`, IV = `data.token[:16]` (NUL padded), PKCS7. Plaintext JSON: `username`, `password`, `deviceId`, `broker`, optionally `devicecrt`/`devicepk` (client cert, PEM). |
| `POST <fileUploadurl>` | multipart, **file field must be `gcode`** (`file` and `filename` give `{"code":19007,"message":"Invalid gcode file"}`). Header `X-File-Length: <bytes>`. Reply `{"code":200,"data":{"gcode":"<stored name>"}}`. |

**Upload puts the printer into "downloading files" until a print-start command follows.** Without
it the screen stays there until a power cycle. Always upload and start together.

Port 80 answers `204` with no content; there is no web UI on stock firmware.

## MQTT, port 9883 (TLS)

TLS with a self-signed server certificate (don't verify). Present `devicecrt`/`devicepk` if the
handshake returned them. Username/password from the handshake.

- Commands: `anycubic/anycubicCloud/v1/{web|slicer}/printer/<modelId>/<deviceId>/<type>`
  - `slicer/` for `print/start` (that's what Anycubic Slicer uses); `web/` for queries and controls.
- Reports: subscribe `anycubic/anycubicCloud/v1/printer/+/<modelId>/<deviceId>/#`;
  replies arrive on `.../printer/public/<modelId>/<deviceId>/<type>/report`.
- Envelope: `{"type", "action", "timestamp": <ms>, "msgid": <uuid4>, "data": {...}|null}`.
- Reply: same `type`/`action`, plus `state`, `code` (200 = ok), `msg`, `data`.

### Commands

| type / action | data | Status |
|---|---|---|
| `status` / `query` | null | ✅ verified: `state` = `free` / `busy` |
| `info` / `query` | null | ✅ verified: `data.state`, `data.temp{curr_hotbed_temp,curr_nozzle_temp,target_*}`, `data.project{state,progress,curr_layer,total_layers,remain_time(min),print_time,filename,pause,...}` (null when idle), `data.version`, `features{...}` |
| `multiColorBox` / `getInfo` | null | ✅ verified: `data.multi_color_box[0]`: `slots[{index,type,color[r,g,b],status(5=loaded)}]`, `loaded_slot`, `drying_status{status(1=on),target_temp,duration,remain_time}`, `temp`, `humidity`, `feed_status` |
| `file` / `listLocal` | `{"path":"/"}` | ✅ verified: `data.records[{filename,size,timestamp(ms),is_dir,plate_number}]` |
| `file` / `listUdisk` | `{"path":"/"}` | ✅ verified (empty list without a USB stick) |
| `print` / `start` (slicer ns) | see below | ✅ verified: printer goes `busy`, project state `auto_leveling`, then prints |
| `video` / `startCapture` | null | ✅ verified reply: code `11401` "camera not connected" on this printer (no camera module) |
| `print` / `pause`, `resume`, `stop` | `{"taskid":"-1"}` | ⚠️ from kobra-connect docs, not yet tested here |
| `light` / `control` | `{"type":3,"status":0/1,"brightness":0-100}` | ⚠️ from kobra-connect docs, not yet tested here |
| `file` / `deleteLocal`, `deleteUdisk` | `{"path":"/","filenames":[...]}` | ⚠️ action name from Anycubic's library; **payload is a guess**, not yet tested |

Seen in Anycubic Slicer's protocol library but not implemented: `axis/move`, `moveToCoordinates`,
`setSpeed`, `feedFilament`/`finishFeedFilament`, `setAutoFeed`, drying control, `renameFile`,
`listVideo`/`deleteVideo` (timelapse), z-offset calibration, `objects_skip_parts`. There is **no raw
G-code command** on stock firmware (that needs Rinkhals firmware).

### print / start payload

```json
{"taskid": "-1", "url": "", "filename": "<stored name>", "md5": "<md5 of file>", "filepath": null,
 "filetype": 1, "project_type": 1, "filesize": 1755012,
 "ams_settings": {"use_ams": true, "ams_box_mapping": [
   {"paint_index": 0, "ams_index": 3, "paint_color": [242,117,78,255], "ams_color": [250,250,250],
    "material_type": "PLA"}]},
 "task_settings": {"auto_leveling": 1, "vibration_compensation": 0, "flow_calibration": 0, "dry_mode": 0,
   "timelapse": {"status":0,"count":0,"type":0}, "ai_settings": {"status":0,"count":0,"type":0},
   "drying_settings": {"status":0,"target_temp":0,"duration":0,"remain_time":0},
   "model_objects_skip_parts": []}}
```

`paint_index` = filament/tool number in the G-code (`T0`…), `ams_index` = ACE slot, 0-based.
The G-code itself only emits `T<n>` on filament change (see the machine preset's
`change_filament_gcode`); the firmware does the cutting, purging and slot switching.

## Observed behaviour

- During a print the printer reports no line number or file position: only `curr_layer`, integer `progress`, `print_time`/`remain_time` in minutes (both in `info` replies and pushed reports). The firmware counts layers at `;LAYER_CHANGE` (or Cura's `;LAYER:`). `multiColorBox/autoUpdateInfo` is pushed when the ACE loads a slot (`loaded_slot`).
- After cancelling during heat-up the nozzle target can stay at the print temperature
  (seen: 225 °C while `free`). Turn it off on the touchscreen; there is no LAN command for idle temps.
- Wi-Fi latency to the printer varies a lot (4–220 ms); right after boot `/info` may time out for
  ~30 s. `lan.http_json()` retries once.
- The firmware also accepts `.gcode.3mf` (Anycubic Slicer's format); the file list shows them.
