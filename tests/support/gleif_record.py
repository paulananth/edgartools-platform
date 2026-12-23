"""One invented GLEIF company record, as filed."""



def raw():
    return {'LEI':{'$':'HWUPKR0MPOU8FGXBT394'},'Entity':{
        'EntityCategory':{'$':'GENERAL'},'LegalName':{'$':' Example '},
        'LegalAddress':{'FirstAddressLine':{'$':' \x1cMain\x1f '},
            'AdditionalAddressLine':[{'$':' Suite '},{'$':'\x1c'},{'$':'Wing'}],
            'City':{'$':' City '},'Country':{'$':'US'}},
        'HeadquartersAddress':{'FirstAddressLine':{'$':' Headquarters '},
            'AdditionalAddressLine':[{'$':'1'},{'$':'2'}],
            'Country':{'$':'US'},'PostalCode':{'$':'123'}},'LegalJurisdiction':{'$':'US-DE'}},
        'Registration':{'RegistrationStatus':{'$':'ISSUED'}}}
