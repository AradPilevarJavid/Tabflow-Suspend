{
  description = "TabFlow-Suspend: browser-tab suspension manager";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAllSystems (pkgs: let
        frontend = pkgs.buildNpmPackage {
          pname = "tabflow-suspend-web";
          version = "1.0.4";
          src = ./web_demo/frontend;
          npmDepsHash = "sha256-yBk67r3bIMyGKaVx/KxANaQjn3wmH0LGX+lJYJO9SrQ=";
          buildPhase = ''
            runHook preBuild
            npm run build:static
            runHook postBuild
          '';
          installPhase = ''
            runHook preInstall
            mkdir -p $out
            cp -r out/. $out/
            runHook postInstall
          '';
        };
        pythonApp = pkgs.python3Packages.buildPythonApplication {
          pname = "tabflow-suspend";
          version = "1.0.4";
          src = ./.;
          format = "pyproject";
          nativeBuildInputs = [ pkgs.python3Packages.setuptools pkgs.makeWrapper ];
          pythonImportsCheck = [ "tabflow" ];
          postInstall = ''
            install -Dm644 packaging/tabflow-suspend.desktop $out/share/applications/tabflow-suspend.desktop
            install -Dm644 packaging/tabflow-suspend.svg $out/share/icons/hicolor/scalable/apps/tabflow-suspend.svg
            mkdir -p $out/share/tabflow-suspend/web_demo/backend
            install -m644 web_demo/backend/__init__.py web_demo/backend/sessions.py $out/share/tabflow-suspend/web_demo/backend/
            cp -r ${frontend} $out/share/tabflow-suspend/web
            wrapProgram $out/bin/tabflow-suspend-gui \
              --prefix PYTHONPATH : "$out/share/tabflow-suspend" \
              --set TABFLOW_WEB_DIR "$out/share/tabflow-suspend/web"
          '' + pkgs.lib.optionalString (!pkgs.stdenv.isLinux) ''
            ln -s tabflow-suspend-gui $out/bin/tabflow-suspend-desktop
          '';
          meta = with pkgs.lib; {
            description = "Browser-tab suspension manager with binary and Fibonacci heaps";
            homepage = "https://github.com/AradPilevarJavid/Tabflow-Suspend";
            license = licenses.mit;
            mainProgram = "tabflow-suspend";
            platforms = platforms.unix;
          };
        };

        desktop = pkgs.rustPlatform.buildRustPackage {
          pname = "tabflow-suspend-desktop";
          version = "1.0.4";
          src = ./desktop;
          cargoRoot = "src-tauri";
          buildAndTestSubdir = "src-tauri";
          cargoLock.lockFile = ./desktop/src-tauri/Cargo.lock;
          nativeBuildInputs = [
            pkgs.pkg-config
            pkgs.wrapGAppsHook3
          ];
          buildInputs = with pkgs; [
            webkitgtk_4_1
            gtk3
            glib
            libsoup_3
            librsvg
          ];
          preFixup = ''
            gappsWrapperArgs+=(--set TABFLOW_GUI_SERVER "${pythonApp}/bin/tabflow-suspend-gui")
          '';
        };

        package = pkgs.symlinkJoin {
          name = "tabflow-suspend-1.0.4";
          paths = [ pythonApp ] ++ pkgs.lib.optionals pkgs.stdenv.isLinux [ desktop ];
        };
      in {
        default = package;
      });

      apps = forAllSystems (pkgs: {
        default = {
          type = "app";
          program = "${self.packages.${pkgs.system}.default}/bin/tabflow-suspend";
        };
      });

      checks = forAllSystems (pkgs: {
        default = self.packages.${pkgs.system}.default;
      });
    };
}
