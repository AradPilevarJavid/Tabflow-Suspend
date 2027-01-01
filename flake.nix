{
  description = "TabFlow-Suspend: CLI browser-tab suspension manager";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAllSystems (pkgs: {
        default = pkgs.python3Packages.buildPythonApplication {
          pname = "tabflow-suspend";
          version = "1.0.1";
          src = ./.;
          format = "pyproject";
          nativeBuildInputs = [ pkgs.python3Packages.setuptools ];
          pythonImportsCheck = [ "tabflow" ];
          postInstall = ''
            install -Dm644 packaging/tabflow-suspend.desktop $out/share/applications/tabflow-suspend.desktop
            install -Dm644 packaging/tabflow-suspend.svg $out/share/icons/hicolor/scalable/apps/tabflow-suspend.svg
          '';
          meta = with pkgs.lib; {
            description = "Browser-tab suspension manager with binary and Fibonacci heaps";
            homepage = "https://github.com/AradPilevarJavid/Tabflow-Suspend";
            license = licenses.mit;
            mainProgram = "tabflow-suspend";
            platforms = platforms.unix;
          };
        };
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
