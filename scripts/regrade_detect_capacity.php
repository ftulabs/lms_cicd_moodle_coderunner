<?php
/**
 * Detect Jobe cluster capacity and available RAM for auto-scaling regrade workers.
 * Returns JSON: {"jobe_nodes": N, "available_ram_mb": N, "recommended_workers": N}
 *
 * Called by the patched regrade_batch_of_attempts() to dynamically set worker count.
 */

// Method 1: Ask Docker Swarm for Jobe replicas via SSH
// (Moodle VM can SSH to a swarm manager)
function get_jobe_node_count() {
    // Try docker service ls via SSH to a swarm manager
    $output = @shell_exec('ssh -o StrictHostKeyChecking=no -o ConnectTimeout=3 ' . getenv('SWARM_SSH') . ' "docker service ls --filter name=coderunner_jobe --format \"{{.Replicas}}\"" 2>/dev/null');
    if ($output) {
        $total = 0;
        foreach (explode("\n", trim($output)) as $line) {
            // Format: "2/3" or "2/2"
            if (preg_match('/(\d+)\/(\d+)/', $line, $m)) {
                $total += (int)$m[1]; // running count
            }
        }
        if ($total > 0) return $total;
    }

    // Method 2: Probe Jobe with multiple concurrent requests to count unique backends
    // Send requests with sequential Job-IDs, HAProxy hashes them to different backends
    $ch_handles = [];
    $mh = curl_multi_init();
    for ($i = 0; $i < 30; $i++) {
        $ch = curl_init(getenv('JOBE_URL') . '/jobe/index.php/restapi/languages');
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_TIMEOUT => 5,
            CURLOPT_HTTPHEADER => [
                'Accept: application/json',
                "X-CodeRunner-Job-Id: probe_" . md5($i . microtime()),
            ],
            CURLOPT_HEADERFUNCTION => function($ch, $header) use (&$ch_handles, $i) {
                // Try to extract backend server from response headers
                if (stripos($header, 'X-Backend-Server:') === 0) {
                    $ch_handles[$i] = trim(substr($header, 17));
                }
                return strlen($header);
            },
        ]);
        curl_multi_add_handle($mh, $ch);
        $ch_handles[] = $ch;
    }

    // Execute all
    do {
        $status = curl_multi_exec($mh, $active);
        curl_multi_select($mh, 0.1);
    } while ($active && $status == CURLM_OK);

    // Count successful responses (each = a reachable Jobe node)
    $success = 0;
    foreach ($ch_handles as $ch) {
        if (is_resource($ch) || $ch instanceof CurlHandle) {
            if (curl_getinfo($ch, CURLINFO_HTTP_CODE) == 200) $success++;
            curl_multi_remove_handle($mh, $ch);
            curl_close($ch);
        }
    }
    curl_multi_close($mh);

    // If all 30 succeed, we know Jobe is up but can't count exact nodes
    // Estimate: at least the minimum of running responses / 5
    return max(1, min($success, 4)); // conservative fallback
}

function get_available_ram_mb() {
    $meminfo = @file_get_contents('/proc/meminfo');
    if ($meminfo && preg_match('/MemAvailable:\s+(\d+)/', $meminfo, $m)) {
        return (int)($m[1] / 1024); // Convert KB to MB
    }
    return 2048; // Conservative fallback: 2GB
}

$jobe_nodes = get_jobe_node_count();
$available_ram = get_available_ram_mb();

// Each PHP worker uses ~80MB peak
$worker_ram = 80;
$max_by_ram = (int)(($available_ram - 500) / $worker_ram); // Reserve 500MB for system
$max_by_ram = max(1, $max_by_ram);

// Scale: 5 workers per Jobe node (Jobe can handle concurrent requests)
$ideal_by_jobe = $jobe_nodes * 5;

// Final: minimum of RAM limit and Jobe-scaled, capped at 30
$recommended = min($max_by_ram, $ideal_by_jobe, 30);
$recommended = max(4, $recommended); // At least 4

echo json_encode([
    'jobe_nodes' => $jobe_nodes,
    'available_ram_mb' => $available_ram,
    'max_by_ram' => $max_by_ram,
    'ideal_by_jobe' => $ideal_by_jobe,
    'recommended_workers' => $recommended,
]);
