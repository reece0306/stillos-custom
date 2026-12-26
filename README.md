# Customized stillOS &nbsp; [![bluebuild build badge](https://github.com/blue-build/template/actions/workflows/build.yml/badge.svg)](https://github.com/blue-build/template/actions/workflows/build.yml)

stillOS with personal enhancements applied. 

## Credits
* jayashankarvr: rlm
* erhanzeyrek: gnome-wifi-hotspot
* Project Bluefin: systemd service
* peterfixit: Mounty
* Stuart Hayhurst: Alphabetical App Grid
* Mission Center Developers
* Heliguy: Warehouse
* jguece: Overview Seamless Zoom

> [IMPORTANT NOTICE]  
> This project is not endorsed by stillHQ in any way, shape, or form.

## Enhancements
* Resource Limit Manager (rlm) preinstalled
    + rlm-guard.service is also active by default on all users
* gnome-wifi-hotspot preinstalled and activated by default.
* Replaced zram-generator with zswap and the shrinker, using a systemd service from Bluefin to create the swapfile.
* Preinstall Mounty for easier drive mounting
* Cupertino (MacOS) theme is set as the default
* Alphabetical App Grid
* Mission Center with additional configuration prebaked
* Warehouse (to manage Flatpak)
* Overview Seamless Zoom (to remove background popping at the bottom)

## Installation

> [WARNING]  
> [bootc rebases are experimental](https://www.fedoraproject.org/wiki/Changes/OstreeNativeContainerStable), try at your own discretion.

To rebase an existing stillOS installation to this build:

- First rebase to the unsigned image, to get the proper signing keys and policies installed:
  ```
  bootc switch ghcr.io/reece0306/stillos-custom:latest
  ```
- Reboot to complete the rebase:
  ```
  systemctl reboot
  ```
- Then rebase to the signed image, like so:
  ```
  bootc switch --enforce-container-sigpolicy ghcr.io/reece0306/stillos-custom:latest
  ```
- Reboot again to complete the installation
  ```
  systemctl reboot
  ```

The `latest` tag will automatically point to the latest build. That build will still always use the stillOS version specified in `recipe.yml`.


## Verification

These images are signed with [Sigstore](https://www.sigstore.dev/)'s [cosign](https://github.com/sigstore/cosign). You can verify the signature by downloading the `cosign.pub` file from this repo and running the following command:

```bash
cosign verify --key cosign.pub ghcr.io/reece0306/stillos-custom
```
