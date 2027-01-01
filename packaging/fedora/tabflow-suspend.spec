Name:           tabflow-suspend
Version:        1.0.4
Release:        1%{?dist}
Summary:        Browser-tab suspension manager with binary and Fibonacci heaps
License:        MIT
URL:            https://github.com/AradPilevarJavid/Tabflow-Suspend
Source0:        %{url}/releases/download/v%{version}/tabflow-suspend-%{version}.tar.gz
BuildArch:      x86_64
BuildRequires:  python3 cargo rust pkgconf-pkg-config
BuildRequires:  webkit2gtk4.1-devel gtk3-devel librsvg2-devel
Requires:       python3 >= 3.10 webkit2gtk4.1 gtk3 librsvg2

%description
TabFlow-Suspend is a command-line browser-tab suspension manager with
parent/child blocking, formula-based scores, and selectable binary and
Fibonacci min-heap backends.

%prep
%setup -q

%build
cd desktop/src-tauri
cargo build --release --locked

%check
python3 main.py examples/sample1.in | diff -u examples/sample1.out -
python3 main.py --heap fibonacci examples/sample2.in | diff -u examples/sample2.out -

%install
install -d %{buildroot}/opt/tabflow-suspend/bin
cp -r tabflow main.py %{buildroot}/opt/tabflow-suspend/
install -d %{buildroot}/opt/tabflow-suspend/web_demo/backend
install -m644 web_demo/backend/__init__.py web_demo/backend/sessions.py \
  %{buildroot}/opt/tabflow-suspend/web_demo/backend/
cp -r web_demo/frontend/out %{buildroot}/opt/tabflow-suspend/web
install -m755 packaging/launcher.sh %{buildroot}/opt/tabflow-suspend/bin/tabflow-suspend
install -m755 packaging/launcher-gui.sh %{buildroot}/opt/tabflow-suspend/bin/tabflow-suspend-gui
install -m755 desktop/src-tauri/target/release/tabflow-suspend-desktop \
  %{buildroot}/opt/tabflow-suspend/bin/tabflow-suspend-desktop
install -d %{buildroot}%{_bindir}
ln -s /opt/tabflow-suspend/bin/tabflow-suspend %{buildroot}%{_bindir}/tabflow-suspend
ln -s /opt/tabflow-suspend/bin/tabflow-suspend-gui %{buildroot}%{_bindir}/tabflow-suspend-gui
ln -s /opt/tabflow-suspend/bin/tabflow-suspend-desktop %{buildroot}%{_bindir}/tabflow-suspend-desktop
install -m644 LICENSE %{buildroot}/opt/tabflow-suspend/LICENSE
install -m644 README.md %{buildroot}/opt/tabflow-suspend/README.md
install -Dm644 packaging/tabflow-suspend.desktop %{buildroot}%{_datadir}/applications/tabflow-suspend.desktop
install -Dm644 packaging/tabflow-suspend.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/tabflow-suspend.svg

%files
/opt/tabflow-suspend
%{_bindir}/tabflow-suspend
%{_bindir}/tabflow-suspend-gui
%{_bindir}/tabflow-suspend-desktop
%{_datadir}/applications/tabflow-suspend.desktop
%{_datadir}/icons/hicolor/scalable/apps/tabflow-suspend.svg
