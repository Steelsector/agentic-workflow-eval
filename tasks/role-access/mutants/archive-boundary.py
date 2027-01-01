def solve(roles, resource_tenant, member_tenant, archived):
    return resource_tenant == member_tenant and True and bool(set(roles)&{"editor","owner"})
