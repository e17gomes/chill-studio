$root=(Get-Process 'Chill Studio').Id
$all=Get-CimInstance Win32_Process
$ids=@($root)
do{$prev=$ids.Count;$ids+=@($all | Where-Object {$_.ParentProcessId -in $ids -and $_.ProcessId -notin $ids} | ForEach-Object ProcessId)}while($ids.Count -gt $prev)
$mem=Get-CimInstance Win32_PerfFormattedData_PerfProc_Process | Where-Object {$_.IDProcess -in $ids}
$mem | Group-Object {$_.Name.Split('#')[0]} | ForEach-Object {"$($_.Name) $($_.Count) "+(($_.Group | Measure-Object WorkingSetPrivate -Sum).Sum / 1MB)}
"total MiB "+(($mem | Measure-Object WorkingSetPrivate -Sum).Sum / 1MB)
