Name:           tabflow-suspend
Version:        1.0.2
Release:        1%{?dist}
Summary:        Browser-tab suspension manager with binary and Fibonacci heaps
License:        MIT
URL:            https://github.com/AradPilevarJavid/Tabflow-Suspend
Source0:        %{url}/releases/download/v%{version}/tabflow-suspend-%{version}.tar.gz
BuildArch:      noarch
BuildRequires:  python3
Requires:       python3 >= 3.10

%description
TabFlow-Suspend is a command-line browser-tab suspension manager with
parent/child blocking, formula-based scores, and selectable binary and
Fibonacci min-heap backends.

%prep
%setup -q

%build

%check
python3 main.py examples/sample1.in | diff -u examples/sample1.out -
python3 main.py --heap fibonacci examples/sample2.in | diff -u examples/sample2.out -

%install
install -d %{buildroot}%{_datadir}/tabflow-suspend
cp -r tabflow main.py %{buildroot}%{_datadir}/tabflow-suspend/
install -d %{buildroot}%{_datadir}/tabflow-suspend/web_demo/backend
install -m644 web_demo/backend/__init__.py web_demo/backend/sessions.py \
  %{buildroot}%{_datadir}/tabflow-suspend/web_demo/backend/
cp -r web_demo/frontend/out %{buildroot}%{_datadir}/tabflow-suspend/web
install -Dm755 packaging/launcher.sh %{buildroot}%{_bindir}/tabflow-suspend
install -Dm755 packaging/launcher-gui.sh %{buildroot}%{_bindir}/tabflow-suspend-gui
install -Dm644 LICENSE %{buildroot}%{_datadir}/licenses/%{name}/LICENSE
install -Dm644 README.md %{buildroot}%{_datadir}/doc/%{name}/README.md
install -Dm644 packaging/tabflow-suspend.desktop %{buildroot}%{_datadir}/applications/tabflow-suspend.desktop
install -Dm644 packaging/tabflow-suspend.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/tabflow-suspend.svg

%files
%{_bindir}/tabflow-suspend
%{_bindir}/tabflow-suspend-gui
%{_datadir}/tabflow-suspend
%{_datadir}/applications/tabflow-suspend.desktop
%{_datadir}/icons/hicolor/scalable/apps/tabflow-suspend.svg
%license %{_datadir}/licenses/%{name}/LICENSE
%doc %{_datadir}/doc/%{name}/README.md
