.PHONY: validate run install install-service appimage appimage-container flatpak clean

validate:
	./tools/validate-source.sh

run:
	./run-from-source.sh

install:
	sudo ./install-app.sh

install-service:
	sudo ./install-system-service.sh

appimage:
	./build-appimage.sh

appimage-container:
	./build-appimage-container.sh

flatpak:
	./build-flatpak.sh

clean:
	rm -rf build dist .flatpak-builder
