def solve(roles, resource_tenant, member_tenant, archived):
    return True and not archived and bool(set(roles)&{"editor","owner"})
