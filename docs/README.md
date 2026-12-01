# Documentation

**English** | [Deutsch](README.de.md)

The guides for Teltonika Control. The [main README](../README.md) describes
every feature, option and the troubleshooting; the pages here go deeper on
setup, dashboards and everyday use. Every page has a German version, linked at
the top of the page.

## Where to start

| I want to... | Read |
|---|---|
| Connect my router to Home Assistant for the first time | [Getting started](getting-started.md) |
| Have a ready-made dashboard for the road | [Dashboard](dashboard.md) |
| Switch port forwards and firewall rules from Home Assistant | [Firewall dashboard](firewall-dashboard.md) |
| Get notified or let Home Assistant react | [Automation examples](automation-examples.md) |
| Keep the router safe and the setup tidy | [Best practices](best-practices.md) |

## The pages

- **[Getting started](getting-started.md)**: from a Teltonika RUTC or RUTX
  router to working controls in Home Assistant, in 13 steps (about 15 minutes):
  router user, permissions, login test, installation, a first dashboard card,
  everyday tasks, options and the optional VPN check. It ends with
  troubleshooting.
- **[Dashboard](dashboard.md)**: the sample dashboard with coloured pills. It
  shows the active uplink, Wi-Fi and mobile data and has buttons for what you
  need on the road. It explains how to replace the placeholder entity IDs,
  what the cards and the small buttons mean, and the pop-ups for SMS, firmware
  and the devices on the Wi-Fi.
- **[Firewall dashboard](firewall-dashboard.md)**: a separate dashboard with
  the router's port forwards and traffic rules, only needed when your router
  has such rules.
- **[Automation examples](automation-examples.md)**: ready-made automations,
  for example a mobile data volume warning, a hotspot that needs a login, a
  lost Wi-Fi, SMS commands, the position by SMS, a new firmware at night and
  moving the home zone with the camper.
- **[Best practices](best-practices.md)**: short rules for router access,
  firewall switches, uplinks and hotspots, mobile data, automations,
  performance and dashboards, and what to do when something is wrong.

## Related files

- [README](../README.md): features, installation, options and troubleshooting
- [Changelog](../CHANGELOG.md): what changed in each version
- [dashboards/](../dashboards/): the dashboard files themselves, with a
  `.de.yaml` for each one for a Home Assistant that runs in German
