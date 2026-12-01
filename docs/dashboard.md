# Dashboard for Teltonika Control

**English** | [Deutsch](dashboard.de.md)

A ready-made dashboard for your router. It shows the active uplink, the
Wi-Fi and mobile data state, and gives you buttons for the actions you need
on the road: Wi-Fi first or mobile first, hotspot login, restarting the
mobile connection, switching the SIM and switching the router's own Wi-Fi.

The design uses coloured pills in two columns, with colour-coded badges at
the top, in the style of the Bubble Card and Mushroom frontend cards. The
file is [dashboards/teltonika-control.yaml](../dashboards/teltonika-control.yaml).

![The sample dashboard](images/dashboard-sample.png)

The screenshot shows the German interface of a RUTC50 in a camper. The map is
blurred. Your labels follow your Home Assistant language.

## What you need

Prerequisites for the integration:

- Teltonika Control installed and set up, see the
  [getting started guide](getting-started.md).
- The current version of the integration; the file matches the latest release.
  Pills for optional features (VPN, WireGuard, failover, data limit, firewall,
  SMS, firmware) hide themselves while their entities do not exist, and you can
  delete the ones you do not want. With an older version, delete the pills whose
  entities do not exist yet, see the [changelog](../CHANGELOG.md).
- Home Assistant 2024.8 or newer for the `perform-action` button setting.

Prerequisites for this dashboard only. They are not needed for the
integration and not for any other dashboard of yours:

- **Bubble Card** (Frontend, HACS) draws the pills and the buttons. The
  dashboard does not work without it. The SMS, firmware and Wi-Fi devices
  pop-ups need version 3.2.0 or newer.
- **Mushroom** (Frontend, HACS) draws the coloured badges at the top. It is
  optional: delete the `badges:` block from the file if you do not want to
  install it.

Install them in HACS under **Frontend**, restart or reload the browser page
afterwards, and then continue with step 1.

The **VPN** pill needs no extra card. It stays hidden until you set a VPN
check host in the integration options, see
[step 12 of the getting started guide](getting-started.md#step-12-optional-vpn-check).

## Step 1: List your entity IDs

Entity IDs are created from the device name, the entity name and the area.
They differ between installations and between languages, so the dashboard
file contains placeholders. Get your real IDs first:

1. Go to **Developer tools**, **Template**.
2. Paste the template below. It lists every entity of the integration.

```jinja
{% for e in integration_entities('teltonika_control') | sort %}
{{ e }}  -  {{ state_attr(e, 'friendly_name') }}
{% endfor %}
```

Keep the result open, you need it in the next step. Disabled entities are not
listed. The dashboard does not use any of them.

## Step 2: Adjust the placeholders

The file uses two placeholders in all entity IDs:

| Placeholder | Replace with | Example |
|---|---|---|
| `my_router` | the part of your router entity IDs before the entity name | `rutc50_lan` |
| `my_modem` | the same for the modem entities | `internal_modem` |

For the entity `sensor.my_router_uplink` your list shows, for example,
`sensor.rutc50_lan_uplink`, so `my_router` becomes `rutc50_lan`. If you put
the router into an area, the area is part of the prefix, for example
`it_equipment_rutc50_lan`.

Use find and replace in a text editor on a copy of the file:

1. Replace `my_router` with your router prefix.
2. Replace `my_modem` with your modem prefix.
3. Replace `my_wifi` in the two switch entities with the name of your
   router's own Wi-Fi, as it appears in your list.
4. Replace `homebase` in the two WireGuard entities with the name of your
   WireGuard instance, or delete that pill if you have none.
5. Replace `sim_1` in the data limit entities with your SIM slot. Delete the
   blocks you do not need. They hide themselves while their entities do not
   exist. The failover pill needs no change, it uses the entity that exists
   once per kind on every router. The **Firewall** pill links to the
   [firewall dashboard](firewall-dashboard.md) and needs only the router prefix.

If Home Assistant runs in German, use the German file
[dashboards/teltonika-control.de.yaml](../dashboards/teltonika-control.de.yaml)
instead of the English one. It has the same content with the German entity ID
endings (for example `uplink_ip_adresse`), so only the placeholders of this
step are left to replace. The firewall and SMS dashboards have `.de.yaml`
files too. The German files are generated from the English ones by
`tools/make_dashboards_de.py`, do not edit them by hand. The cards keep their
English labels.

If Home Assistant runs in another language than English or German, the ending
of each entity ID is in that language too. Entity IDs are built from the
translated entity name in the language Home Assistant used when the entity was
created, and they do not change when you switch the language later. Compare
each ID in the file with your list and fix the ones that
differ. These are the entities the dashboard uses:

| Name in the English interface | Placeholder ID in the file |
|---|---|
| Uplink | `sensor.my_router_uplink` |
| Uplink IP address | `sensor.my_router_uplink_ip_address` |
| Wi-Fi network | `sensor.my_router_wi_fi_network` |
| Wi-Fi signal | `sensor.my_router_wi_fi_signal` |
| Wi-Fi band | `sensor.my_router_wi_fi_band` |
| Wi-Fi link speed | `sensor.my_router_wi_fi_link_speed` |
| Hotspot login | `sensor.my_router_hotspot_login` |
| Internet | `binary_sensor.my_router_internet` |
| VPN reachable (optional) | `binary_sensor.my_router_vpn_reachable` |
| VPN latency (optional) | `sensor.my_router_vpn_latency` |
| WireGuard enabled (optional, one per instance) | `switch.my_router_wireguard_homebase_enabled` |
| Reconnect WireGuard (optional) | `button.my_router_reconnect_wireguard_homebase` |
| Uptime | `sensor.my_router_uptime` |
| DHCP clients | `sensor.my_router_dhcp_clients` |
| CPU load | `sensor.my_router_cpu_load` |
| Memory usage | `sensor.my_router_memory_usage` |
| Uplink priority | `select.my_router_uplink_priority` |
| Reconnect Wi-Fi | `button.my_router_reconnect_wi_fi` |
| Reboot router | `button.my_router_reboot_router` |
| Access point (one per Wi-Fi band) | `switch.my_router_access_point_my_wifi_2_4_ghz` |
| Wi-Fi clients (one per Wi-Fi band) | `sensor.my_router_wi_fi_clients_my_wifi_2_4_ghz` |
| Operator | `sensor.my_modem_operator` |
| Network type | `sensor.my_modem_network_type` |
| Network registration | `sensor.my_modem_network_registration` |
| Roaming | `binary_sensor.my_modem_roaming` |
| Allow data roaming SIM 1, SIM 2 | `switch.my_modem_allow_data_roaming_sim_1`, `_sim_2` |
| Band | `sensor.my_modem_band` |
| RSRP, RSRQ, SINR | `sensor.my_modem_rsrp`, `_rsrq`, `_sinr` |
| Temperature | `sensor.my_modem_temperature` |
| Data used today, Data used this month (optional) | `sensor.my_router_data_used_today`, `sensor.my_router_data_used_this_month` |
| Mobile data connected | `binary_sensor.my_modem_mobile_data_connected` |
| No SIM in the active slot | `binary_sensor.my_modem_no_sim_in_the_active_slot` |
| Data limit used, data used, reached (optional, per SIM) | `sensor.my_router_data_limit_used_sim_1`, `sensor.my_router_data_used_sim_1`, `binary_sensor.my_router_data_limit_reached_sim_1` |
| Failover mobile online (optional) | `binary_sensor.my_router_failover_mobile_online` |
| Open port forwards, firewall rules open to the internet (optional) | `sensor.my_router_open_port_forwards`, `sensor.my_router_firewall_rules_open_to_the_internet` |
| SMS messages, Firmware (optional) | `sensor.my_router_sms_messages`, `update.my_router_firmware` |
| SMS number, SMS text, Send SMS, SMS send result (optional, for the pop-up) | `text.my_router_sms_number`, `text.my_router_sms_text`, `button.my_router_send_sms`, `sensor.my_router_sms_send_result` |
| Firmware status sensor, Download firmware, Install firmware (optional, for the pop-up) | `sensor.my_router_firmware_status`, `button.my_router_download_firmware`, `button.my_router_install_firmware` |
| Restart mobile connection | `button.my_modem_restart_mobile_connection` |
| SIM slot | `select.my_modem_sim_slot` |
| Scan for Wi-Fi networks | `button.my_router_scan_for_wi_fi_networks` |
| Found networks | `select.my_router_found_networks` |
| Wi-Fi password | `text.my_router_wi_fi_password` |
| Add selected network | `button.my_router_add_selected_network` |
| Last Wi-Fi action | `sensor.my_router_last_wi_fi_action` |
| Saved networks | `select.my_router_saved_networks` |
| Connect selected network | `button.my_router_connect_selected_network` |
| Remove selected network | `button.my_router_remove_selected_network` |
| Position | `device_tracker.my_router_position` |
| GPS speed, altitude, satellites, accuracy | `sensor.my_router_gps_speed`, `_gps_altitude`, `_gps_satellites`, `_gps_accuracy` |

A router without a second SIM has no **SIM slot** select, a router without
Wi-Fi has no Wi-Fi entities and a router without GPS has no GPS entities.
Delete the cards for entities you do not have.

## Step 3: Create the dashboard

1. Go to **Settings**, **Dashboards**, **Add dashboard**.
2. Choose **New dashboard from scratch**, give it a name such as
   `Teltonika Control` and create it.
3. Open the new dashboard, select the pencil (edit), then the three dots and
   **Raw configuration editor**.
4. Replace the content with your adjusted file and save.

If a card shows "Entity not found", the ID in the file does not match your
list. Fix that entity and save again.

## What the cards do

- **Badges** at the top: uplink, RSRP, SINR, network type and speed, coloured
  green, orange or red by value. They need Mushroom.
- **Connection**: the active uplink pill is green for Wi-Fi, orange for mobile
  data and red for anything else, with the uplink IP as small pill. The Wi-Fi
  pill shows band, signal and speed, turns orange when the Wi-Fi has no
  internet (a hotspot login page) and red when the Wi-Fi is gone. The **VPN**
  pill is green with the latency or red when the host behind the tunnel does
  not answer. It only appears when you set a VPN check host in the options,
  see the [VPN check](../README.md#vpn-check). A **failover** pill for mobile
  data is green while the router's own check says a mobile interface is online
  and red when none is. There is no Wi-Fi pill, because the router's check can
  say `offline` for a Wi-Fi that works, see [Failover](../README.md#failover).
- **Wi-Fi first and Mobile first** are two buttons without a drop-down. The
  active priority is coloured, the other one is grey, so they also show the
  current state. They call `teltonika_control.set_priority`. With Wi-Fi
  first, the integration goes back to mobile data when the Wi-Fi has no
  internet after 25 seconds.
- **Router control**: restart the mobile connection, reconnect the Wi-Fi and
  reboot the router. The hotspot button changes with the state: it starts
  `teltonika_control.portal_mode`, shows that it waits, and reports when the
  Wi-Fi has internet, see
  [hotspots with a login page](../README.md#hotspots-with-a-login-page). With a
  WireGuard instance on the router, a **Restart WireGuard tunnel** pill appears
  while the instance is switched on (replace `homebase` in its two entity IDs
  with the name of your instance, or delete the pill).
- **Firewall**: the **Open firewall** pill opens the separate
  [firewall dashboard](firewall-dashboard.md) with the port forwards and traffic
  rules. It only links there and changes nothing, the arrow on its right shows
  that. It is green while nothing is open to the internet. While a port forward
  or a rule is on it turns orange and shows two small counters, the port
  forwards that are on and the rules open to the internet. It only appears while
  the router has such rules.
- **Router health**, below the reboot pill: uptime, DHCP clients, CPU load and
  memory usage.
- **SMS and firmware** (optional, each pill hides itself while the router does
  not offer the data): **SMS on the router** shows the number of stored
  messages. Tapping it, or its small send icon, opens the **Send SMS** pop-up
  with the number and text fields, a Send button that asks for confirmation and
  the **Inbox** with the newest messages. **Firmware** is orange with "Update
  available" while the router has found a newer stable release. Tapping it opens
  the **Firmware** pop-up with the update state, the installed version, the new
  version (only while the router has found one), the status and the buttons
  **Download firmware** and **Install firmware**, both with a confirmation. The
  install entity is disabled by default, see
  [Firmware update](../README.md#firmware-update).
- **Mobile data**: operator, network type, a **Network registration** pill
  (plain at home, orange while roaming), two pills for the data roaming of SIM
  1 and SIM 2 (green when on, grey when off, with a switch on the right; tap
  to change, and allowing asks for confirmation), signal values, the active
  SIM with SIM 1 and SIM 2 buttons, modem temperature and the mobile data used
  today and this month. Under **Connection**, a red **No SIM in the active
  slot** pill appears while the active slot is empty. A
  **Data limit** pill (only with a limit set on the router) shows the used part
  of the limit in percent, orange from 80 percent and red when the limit is
  reached, with the used data as small pill.
- **Add a Wi-Fi network**, in three steps:
  1. Press **Scan** (the pill) and choose a network with **Choose**. The list
     hides networks that are already saved in the same band and shows each
     network once per band with its best signal.
  2. The chosen network is highlighted: its pill gets a green border and
     shows the name. Before you choose, a grey hint says "Scan first, then
     choose a network".
  3. On the highlighted pill, press the **Password** (key) button to enter the
     password. A secured network needs one of at least 8 characters, open
     networks need none. Then press **Add**. If the key button shows no
     input field in your Home Assistant version, use the action
     `teltonika_control.join_wifi` instead, see the
     [getting started guide](getting-started.md#add-a-wi-fi-network).

  The result pill tells you what happened. Mobile data stays preferred, so a
  new network never breaks your connection by itself.
- **Saved Wi-Fi networks**: choose a saved network (a Wi-Fi client or an entry
  of the Multi AP list) and press **Connect** to make the router try it now
  (a Multi AP entry moves to the top of the list), or **Remove**. The last
  Multi AP entry cannot be removed. Below it, the router's own Wi-Fi has a
  switch per band and a **Devices on the Wi-Fi** pill with the number of
  connected devices per band. Its note button opens a pop-up with the list of
  the devices, see [Pop-up: Devices on the Wi-Fi](#pop-up-devices-on-the-wi-fi).
- **GPS**: a map with the router's position plus speed, altitude, satellites
  and accuracy, on routers with GPS.

Every action that interrupts the connection asks for confirmation first.

### Pop-ups: SMS and firmware

Both pop-ups open from a pill. The number in the SMS picture is hidden.

![The Send SMS pop-up](images/send-sms.png)

![The Firmware pop-up](images/firmware-update.png)

They are standalone Bubble Card pop-ups (Bubble Card 3.2.0 or newer, the cards
inside are listed under `cards`) at the end of the section and take no room
until they are opened. The big pop-up header is hidden (`show_header: false`)
and a **separator** card is the heading. Close a pop-up by tapping outside of
it, or remove that line to get the header with the close button back. If you
prefer a page of its own for the SMS fields, use
[dashboards/teltonika-sms.yaml](../dashboards/teltonika-sms.yaml) and let the
pill navigate to it as the firewall pill does.

### Pop-up: Devices on the Wi-Fi

The **Devices on the Wi-Fi** pill shows how many devices are connected per
band. Its third small button, the **note** (`mdi:note-text`), opens a pop-up
with one table of every device on both bands: name, MAC address, IP address,
band and signal. The list stays out of the way until you ask for it instead of
filling the page below the pill. It needs version 0.24.0 or newer of the
integration and no helper entity: the table is a template in a markdown card.

![The Devices on the Wi-Fi pill with the note button on the right](images/wifi-devices-pill.png)

![The Devices on the Wi-Fi pop-up](images/wifi-devices-popup.png)

The MAC addresses in the picture are hidden.

To build it:

1. Look up the entity IDs of your **Wi-Fi clients** sensors, one per band
   (Settings, Devices & services, Entities, search for "Wi-Fi clients").
2. Add a third small button with the note icon to the pill. It opens the
   pop-up by its hash:

   ```yaml
   - entity: sensor.my_router_wi_fi_clients_my_wifi_2_4_ghz
     icon: mdi:note-text
     show_icon: true
     show_name: false
     show_state: false
     state_background: false
     tap_action:
       action: navigate
       navigation_path: "#wifi-devices"
   ```

3. Add the pop-up next to the pill. The template builds one list from the
   `clients` attribute of every sensor named in its first list; add one more
   entry for every further access point:

   ```yaml
   - type: custom:bubble-card
     card_type: pop-up
     hash: "#wifi-devices"
     show_header: false
     cards:
       - type: custom:bubble-card
         card_type: separator
         name: Devices on the Wi-Fi
         icon: mdi:devices
       - type: markdown
         content: |-
           {% set ns = namespace(rows=[]) %}
           {% for entity, band in [('sensor.my_router_wi_fi_clients_my_wifi_2_4_ghz', '2.4 GHz'), ('sensor.my_router_wi_fi_clients_my_wifi_5_ghz', '5 GHz')] %}
           {% for c in state_attr(entity, 'clients') or [] %}
           {% set ns.rows = ns.rows + [(band, c)] %}
           {% endfor %}
           {% endfor %}
           {% if ns.rows %}
           | Name | MAC | IP | Band | Signal |
           |---|---|---|---|---|
           {% for band, c in ns.rows -%}
           | {{ c.hostname or '-' }} | {{ c.mac }} | {{ c.ip or '-' }} | {{ band }} | {{ (c.signal | int ~ ' dBm') if c.signal is not none else '-' }} |
           {% endfor %}
           {% else %}
           No devices on the Wi-Fi.
           {% endif %}
   ```

The name and the IP address come from the router's DHCP leases. A device
without a lease, for example with a fixed IP address, shows a dash for both.
The signal is the value the router reports for the connection, in dBm.

### What the small buttons on the right mean

The colour of a pill tells you its state, but not that you can tap it. Every
pill that does something therefore has a small button on its right side, and a
pill without one only shows a value:

| Small button | Meaning | Where |
|---|---|---|
| Hand tapping (`mdi:gesture-tap`) | A one-time action: tap to run it | Restart mobile, Reconnect Wi-Fi, Restart WireGuard, the hotspot login pill, SIM 1 and SIM 2, Reboot router |
| Switch, on or off | A switch with two states, shown as it is now | Data roaming of SIM 1 and SIM 2 |
| Filled or empty circle | A choice of two: the filled one is active | Wi-Fi first and Mobile first |
| Text "On" or "Off" | The state of the router's own Wi-Fi per band | Router's own Wi-Fi (2.4 GHz and 5 GHz) |
| Note (`mdi:note-text`) | Opens a pop-up with a list | Devices on the Wi-Fi |

The small button does the same as the pill, including the confirmation. Pills
for values (uplink, internet, signal, counters) have no control button; small
pills with a value (IP address, latency, used data) are only labels.

If you do not like them, delete the `sub_button` block of the pill.

If a pill looks plain or shows an error, Bubble Card is not installed or not
loaded yet. Reload the browser page (Ctrl+F5) after installing it.

## What is not included

A monthly counter for routers without a data limit is not part of this
dashboard. The dashboard shows the data limit of the router (see **Mobile
data** above). Without a limit on the router, use a Utility Meter helper on
the data counters of the modem, see
[step 11 of the getting started guide](getting-started.md#step-11-optional-helpers-for-a-monthly-data-counter).

The dashboard itself needs no helpers, scripts or YAML packages.

## See also

- [Getting started guide](getting-started.md)
- [Firewall dashboard](firewall-dashboard.md)
- [README](../README.md)
