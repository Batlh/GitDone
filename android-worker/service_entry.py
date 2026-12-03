"""Android p4a service entry point. Packager's service argument points to private run dir."""
from android_worker.service import main

raise SystemExit(main())
