param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^NeuroProctor QA [0-9a-f]{32} [a-z-]+$')]
    [string]$ExpectedWindowTitle
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$scope = [System.Windows.Automation.TreeScope]
$element = [System.Windows.Automation.AutomationElement]
$condition = [System.Windows.Automation.Condition]::TrueCondition
$deadline = (Get-Date).AddSeconds(18)
$observedNames = @()
while ((Get-Date) -lt $deadline) {
    $windows = $element::RootElement.FindAll($scope::Children, $condition)
    foreach ($window in $windows) {
        if (-not $window.Current.Name.StartsWith($ExpectedWindowTitle, [StringComparison]::Ordinal)) { continue }
        $browser = Get-Process -Id $window.Current.ProcessId -ErrorAction SilentlyContinue
        if (-not $browser -or $browser.ProcessName -ne 'chrome') { continue }
        try { $window.SetFocus() } catch { }
        $buttons = $window.FindAll($scope::Descendants, [System.Windows.Automation.PropertyCondition]::new($element::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button))
        foreach ($button in $buttons) {
            $name = $button.Current.Name
            if ($name -match '(?i)allow|block|permission') { $observedNames += $name }
            if ($name -notin @('Allow', 'Allow this time', 'Allow while visiting', 'Allow while visiting the site', 'Allow on every visit')) { continue }
            if (-not $button.Current.IsEnabled -or $button.Current.IsOffscreen) { continue }
            $pattern = $button.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
            $pattern.Invoke()
            @{ status = 'INVOKED_NATIVE_ALLOW'; scope = 'EXACT_DISPOSABLE_CHROMIUM_WINDOW'; label = $name } | ConvertTo-Json -Compress
            exit 0
        }
    }
    Start-Sleep -Milliseconds 100
}
@{ status = 'NATIVE_ALLOW_UNAVAILABLE'; scope = 'EXACT_DISPOSABLE_CHROMIUM_WINDOW'; observedPermissionButtonNames = @($observedNames | Select-Object -Unique) } | ConvertTo-Json -Compress
exit 1
