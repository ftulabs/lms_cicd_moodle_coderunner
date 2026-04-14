#!/bin/bash
# Deploy and run grade export on Moodle server, then download results.
# Usage: ./scripts/deploy_export_grades.sh

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOCAL_OUT="$SCRIPT_DIR/../final_exams"
REMOTE_SCRIPT="/tmp/export_grades.php"
REMOTE_OUT="/tmp/final_grades"

echo "=== Uploading export script ==="
scp "$SCRIPT_DIR/export_grades.php" ftds_moodle:$REMOTE_SCRIPT

echo "=== Running export on server ==="
ssh ftds_moodle "sudo -u www-data php $REMOTE_SCRIPT $REMOTE_OUT"

echo "=== Downloading results ==="
rm -rf "$LOCAL_OUT"
mkdir -p "$LOCAL_OUT"
ssh ftds_moodle "cd /tmp && tar czf /tmp/final_grades.tar.gz final_grades/"
scp ftds_moodle:/tmp/final_grades.tar.gz "$LOCAL_OUT/"

echo "=== Creating zip files ==="
cd "$LOCAL_OUT"
tar xzf final_grades.tar.gz
rm final_grades.tar.gz

for course_dir in final_grades/*/; do
    course=$(basename "$course_dir")
    cd "$LOCAL_OUT/$course_dir"
    zip -r "$LOCAL_OUT/${course}_Grades.zip" . > /dev/null
    echo "Created ${course}_Grades.zip"
done

# Clean up extracted dirs
rm -rf "$LOCAL_OUT/final_grades"

echo ""
echo "=== Done ==="
ls -lh "$LOCAL_OUT"/*.zip
