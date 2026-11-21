import sys
sys.path.insert(0, 'apps/api/src')
from neuroproctor.modules.identity.admin_service import AdminAuthService
from neuroproctor.modules.authorization.repository import SQLAuthorizationRepository
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.common.database import create_database
import asyncio

async def test():
    svc = AdminAuthService()
    cred, _, _ = svc.authenticate("prof.mustafa@demo.neuroproctor.edu", "ValidProctor#2026!")
    print("Mustafa authenticated:", cred.email if cred else None)
    print("Mustafa role:", cred.role if cred else None)

    repo = SQLAuthorizationRepository(create_database("sqlite+aiosqlite:///artifacts/neuroproctor_persistent.db"))
    sess = UserSession(
        session_id="test_sess",
        csrf_token="csrf",
        issuer="neuroproctor:local",
        subject=str(cred.id),
        display_name=cred.full_name,
        email=cred.email,
        authenticated_at=1000,
        expires_at=2000,
        role=cred.role,
        institution_id=cred.institution_id
    )
    async with repo.transaction(sess) as tx:
        print("Principal:", tx.principal)
        print("Assignments:", tx.assignments)

asyncio.run(test())
