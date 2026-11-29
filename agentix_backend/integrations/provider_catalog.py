PROVIDERS = (
    {
        'id': 'gmail',
        'display_name': 'Gmail',
        'description': 'Search, read, summarize, draft, and send Gmail with approval.',
        'category': 'communication',
        'supported_capabilities': [
            'gmail.search',
            'gmail.get_message',
            'gmail.get_thread',
            'gmail.summarize',
            'gmail.compose',
            'gmail.resolve_employees',
            'gmail.send',
        ],
        'authentication_method': 'google_oauth2',
        'implemented': True,
    },
    {
        'id': 'google_calendar',
        'display_name': 'Google Calendar',
        'description': 'Calendar scheduling and event integration.',
        'category': 'productivity',
        'supported_capabilities': [],
        'authentication_method': 'google_oauth2',
        'implemented': False,
    },
    {
        'id': 'google_drive',
        'display_name': 'Google Drive',
        'description': 'Google Drive file and folder integration.',
        'category': 'storage',
        'supported_capabilities': [],
        'authentication_method': 'google_oauth2',
        'implemented': False,
    },
    {
        'id': 'google_docs',
        'display_name': 'Google Docs',
        'description': 'Google Docs document integration.',
        'category': 'documents',
        'supported_capabilities': [],
        'authentication_method': 'google_oauth2',
        'implemented': False,
    },
    {
        'id': 'google_sheets',
        'display_name': 'Google Sheets',
        'description': 'Google Sheets spreadsheet integration.',
        'category': 'productivity',
        'supported_capabilities': [],
        'authentication_method': 'google_oauth2',
        'implemented': False,
    },
    {
        'id': 'trello',
        'display_name': 'Trello',
        'description': 'Trello board and card integration.',
        'category': 'project_management',
        'supported_capabilities': [],
        'authentication_method': 'oauth2',
        'implemented': False,
    },
    {
        'id': 'github',
        'display_name': 'GitHub',
        'description': 'GitHub repository and workflow integration.',
        'category': 'development',
        'supported_capabilities': [],
        'authentication_method': 'oauth2',
        'implemented': False,
    },
    {
        'id': 'notion',
        'display_name': 'Notion',
        'description': 'Notion workspace and page integration.',
        'category': 'knowledge',
        'supported_capabilities': [],
        'authentication_method': 'oauth2',
        'implemented': False,
    },
    {
        'id': 'discord',
        'display_name': 'Discord',
        'description': 'Discord server and messaging integration.',
        'category': 'communication',
        'supported_capabilities': [],
        'authentication_method': 'oauth2',
        'implemented': False,
    },
)


def catalog(company_status=None):
    gmail_status = company_status or {
        'connected': False,
        'authorization_status': 'disconnected',
        'health_status': 'disconnected',
        'scopes': [],
        'granted_capabilities': [],
        'email': None,
    }
    providers = []
    for provider in PROVIDERS:
        item = dict(provider)
        item['implementation_status'] = 'implemented' if provider['implemented'] else 'coming_soon'
        item['availability'] = 'available' if provider['implemented'] else 'coming_soon'
        item['configuration_available'] = (
            gmail_status['configuration_available']
            if provider['id'] == 'gmail' and 'configuration_available' in gmail_status
            else False
        )
        if provider['id'] == 'gmail':
            item['connection_status'] = gmail_status
        else:
            item['connection_status'] = {
                'connected': False,
                'authorization_status': 'coming_soon',
                'health_status': 'not_implemented',
                'scopes': [],
                'granted_capabilities': [],
                'email': None,
            }
        providers.append(item)
    return providers
