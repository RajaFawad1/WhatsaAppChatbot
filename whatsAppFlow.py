import logging
import os
from flask import Flask, request, jsonify
import requests
import json
from datetime import datetime
from typing import Dict, List, Any, Optional
from enum import Enum
import time
import sys
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

app = Flask(__name__)
# Enhanced logging configuration
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Console handler
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

werkzeug_logger = logging.getLogger('werkzeug')
werkzeug_logger.disabled = True

logger.info("Starting WhatsApp Flow app...")
# Configuration
class Config:
    ACCESS_TOKEN = 'EAAVj7Lur2KYBO4ZCqoN0W40HqdLQsOKWuZAfoHLnzfLVFVewAZAJLR2VHR5HbPyQSw4LZBDZAHrv89aGxS5S90125W9ZCAqj2AK0xMVJgQwbV9xz1uAZBTABj9YjFbmQImBAZA211pZB63V9vXWiQqGiIGc47A50BxqW7eSJE0pq6NdNkbnIqZAU3hlvsvjnTEoPexZBlylsc24dU1p9raK'
    PHONE_NUMBER_ID = 424013260801975
    VERIFY_TOKEN = 'rdFwRtYunMdGCZXv'
    BASE_API_URL = 'https://c42hhs4zn1.execute-api.af-south-1.amazonaws.com/dev'
    WHATSAPP_API_URL = f'https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages'
    OFFICE_HOURS_START = 9
    OFFICE_HOURS_END = 17
    REQUEST_TIMEOUT = 10
    MAX_RETRIES = 30

# Create session with retry strategy
session = requests.Session()
retry_strategy = Retry(
    total=Config.MAX_RETRIES,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504]
)
session.mount('https://', HTTPAdapter(max_retries=retry_strategy))

class MessageDirection(Enum):
    INCOMING = 1
    OUTGOING = 2

class MaritalStatus(Enum):
    SINGLE = "Single"
    MARRIED_COP = "Married COP"
    MARRIED_ANC = "Married ANC"

class ContactChoice(Enum):
    CALL = "1"
    WHATSAPP = "2"
    EMAIL = "3"

class MessageHandler:
    @staticmethod
    def make_api_request(method: str, url: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Making {method} request to {url} with params {kwargs}")
        try:
            response = session.request(
                method=method,
                url=url,
                timeout=Config.REQUEST_TIMEOUT,
                **kwargs
            )
            response.raise_for_status()
            logger.info(f"API request to {url} successful, status code: {response.status_code}")
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed to {url}: {str(e)}")
            return {"error": str(e)}

    @staticmethod
    def send_whatsapp_message(to_number: str, message: str, message_type: str = "text") -> Dict[str, Any]:
        logger.info(f"Preparing to send WhatsApp message to {to_number}")
        headers = {
            'Authorization': f'Bearer {Config.ACCESS_TOKEN}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'messaging_product': 'whatsapp',
            'to': str(to_number).replace('whatsapp:', ''),
            'type': message_type,
        }
        
        if message_type == "text":
            payload['text'] = {'body': message}
        
        logger.debug(f"Payload for WhatsApp message: {json.dumps(payload)}")
        
        return MessageHandler.make_api_request(
            'POST',
            Config.WHATSAPP_API_URL,
            headers=headers,
            json=payload
        )

    @staticmethod
    def send_welcome_template(username: str, to_number: str) -> Dict[str, Any]:
        logger.info(f"Sending welcome template to {to_number} for user {username}")
        headers = {
            'Authorization': f'Bearer {Config.ACCESS_TOKEN}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            "messaging_product": "whatsapp",
            "to": str(to_number).replace('whatsapp:', ''),
            "type": "template",
            "template": {
                "name": "welcome",
                "language": {
                    "code": "en_US"
                },
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {
                                "type": "text",
                                "text": username
                            }
                        ]
                    }
                ]
            }
        }
        
        logger.debug(f"Payload for welcome template: {json.dumps(payload)}")
        
        return MessageHandler.make_api_request(
            'POST',
            Config.WHATSAPP_API_URL,
            headers=headers,
            json=payload
        )

class DataStore:
    @staticmethod
    def store_message(
        from_number: str,
        to_number: str,
        message_body: str,
        direction: MessageDirection,
        message_sid: Optional[str] = None,
        prev_message: Optional[str] = None
    ) -> Dict[str, Any]:
        """Store a message in the database."""
        logger.info(f"Storing {direction.name} message from {from_number} to {to_number}")
        
        payload = {
            "fromNumber": str(from_number).replace('whatsapp:', ''),
            "toNumber": str(to_number).replace('whatsapp:', ''),
            "messageBody": message_body,
            "direction": direction.value,
            "messageSID": message_sid or "",
            "prevMessage": prev_message or "",
            "timestamp": datetime.utcnow().isoformat(),
            "status": "delivered"
        }
        
        logger.debug(f"Payload for storing message: {json.dumps(payload)}")
        
        return MessageHandler.make_api_request(
            'POST',
            f'{Config.BASE_API_URL}/messaging/storeMessage',
            json=payload
        )

    @staticmethod
    def store_income(user_number: str, income: float) -> Dict[str, Any]:
        """Store user's income information."""
        logger.info(f"Storing income information for user {user_number}: {income}")
        return MessageHandler.make_api_request(
            'POST',
            f'{Config.BASE_API_URL}/messaging/storeIncome',
            json={
                "cellphone": str(user_number).replace('whatsapp:', ''),
                "income": income
            }
        )

    @staticmethod
    def store_dependants(user_number: str, dependants: int) -> Dict[str, Any]:
        """Store user's dependants information."""
        logger.info(f"Storing dependant information for user {user_number}: {dependants}")
        return MessageHandler.make_api_request(
            'POST',
            f'{Config.BASE_API_URL}/messaging/storeNoDendants',
            json={
                "cellphone": str(user_number).replace('whatsapp:', ''),
                "dependants": dependants
            }
        )

    @staticmethod
    def store_marital_status(user_number: str, status: str) -> Dict[str, Any]:
        """Store user's marital status."""
        logger.info(f"Storing marital status for user {user_number}: {status}")
        return MessageHandler.make_api_request(
            'POST',
            f'{Config.BASE_API_URL}/messaging/storeMaritalStatus',
            json={
                "cellphone": str(user_number).replace('whatsapp:', ''),
                "status": status
            }
        )

    @staticmethod
    def store_bureau_confirmation(user_number: str, confirmed: bool) -> Dict[str, Any]:
        """Store user's bureau data confirmation."""
        logger.info(f"Storing bureau confirmation for user {user_number}: {confirmed}")
        return MessageHandler.make_api_request(
            'POST',
            f'{Config.BASE_API_URL}/messaging/storeBureauConfirmation',
            json={
                "cellphone": str(user_number).replace('whatsapp:', ''),
                "confirmed": confirmed
            }
        )

    @staticmethod
    def store_overdraft_confirmation(user_number: str, has_overdraft: bool) -> Dict[str, Any]:
        """Store user's overdraft facility information."""
        logger.info(f"Storing overdraft confirmation for user {user_number}: {has_overdraft}")
        return MessageHandler.make_api_request(
            'POST',
            f'{Config.BASE_API_URL}/messaging/storeOverdraftConfirmation',
            json={
                "cellphone": str(user_number).replace('whatsapp:', ''),
                "hasOverdraft": has_overdraft
            }
        )

    @staticmethod
    def store_contact_choice(user_number: str, contact_method: str) -> Dict[str, Any]:
        """Store user's preferred contact method."""
        logger.info(f"Storing contact choice for user {user_number}: {contact_method}")
        return MessageHandler.make_api_request(
            'POST',
            f'{Config.BASE_API_URL}/messaging/storeContactChoice',
            json={
                "cellphone": str(user_number).replace('whatsapp:', ''),
                "contactMethod": contact_method
            }
        )

    @staticmethod
    def get_previous_messages(user_number: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Retrieve previous messages for a user."""
        logger.info(f"Retrieving up to {limit} previous messages for user {user_number}")
        return MessageHandler.make_api_request(
            'GET',
            f'{Config.BASE_API_URL}/messaging/getMessages',
            params={
                "cellphone": str(user_number).replace('whatsapp:', ''),
                "limit": limit
            }
        )


class ClientDataHandler:
    @staticmethod
    def get_client_details(user_number: str) -> Dict[str, Any]:
        """Retrieve client details."""
        logger.info(f"Retrieving client details for {user_number}")
        response = MessageHandler.make_api_request(
            'POST',
            f'{Config.BASE_API_URL}/messaging/getClientDetails',
            json={"cellphone": str(user_number).replace('whatsapp:', '')}
        )
        logger.debug(f"Client details response for {user_number}: {response}")
        return response

    @staticmethod
    def get_bureau_summary(user_number: str) -> Dict[str, Any]:
        """Retrieve bureau summary for a client."""
        logger.info(f"Retrieving bureau summary for {user_number}")
        response = MessageHandler.make_api_request(
            'GET',
            f'{Config.BASE_API_URL}/messaging/getBureauSummary',
            params={"cellphone": str(user_number).replace('whatsapp:', '')}
        )
        logger.debug(f"Bureau summary response for {user_number}: {response}")
        return response

    @staticmethod
    def get_bureau_detail(user_number: str) -> Dict[str, Any]:
        """Retrieve detailed bureau information."""
        logger.info(f"Retrieving bureau details for {user_number}")
        response = MessageHandler.make_api_request(
            'GET',
            f'{Config.BASE_API_URL}/messaging/getBureauDetail',
            params={"cellphone": str(user_number).replace('whatsapp:', '')}
        )
        logger.debug(f"Bureau detail response for {user_number}: {response}")
        return response

    @staticmethod
    def get_savings_summary(user_number: str) -> Dict[str, Any]:
        """Retrieve savings summary for a client."""
        logger.info(f"Retrieving savings summary for {user_number}")
        response = MessageHandler.make_api_request(
            'GET',
            f'{Config.BASE_API_URL}/messaging/getSavingsSummary',
            params={"cellphone": str(user_number).replace('whatsapp:', '')}
        )
        logger.debug(f"Savings summary response for {user_number}: {response}")
        return response

    @staticmethod
    def get_pre_approval_summary(user_number: str) -> Dict[str, Any]:
        """Retrieve pre-approval summary for a client."""
        logger.info(f"Retrieving pre-approval summary for {user_number}")
        response = MessageHandler.make_api_request(
            'GET',
            f'{Config.BASE_API_URL}/messaging/getPreApprovalSummary',
            params={"cellphone": str(user_number).replace('whatsapp:', '')}
        )
        logger.debug(f"Pre-approval summary response for {user_number}: {response}")
        return response


class MessageFlowHandler:
    @staticmethod
    def handle_income_flow(user_number: str) -> None:
        """Handle income collection flow."""
        logger.info(f"Handling income flow for {user_number}")
        response = "After factoring in payslip deductions, what is your average monthly net income?"
        MessageHandler.send_whatsapp_message(user_number, response)
        logger.debug(f"Sent income request message to {user_number}")

    @staticmethod
    def process_income_response(user_number: str, message_body: str) -> None:
        """Process income response and store data."""
        logger.info(f"Processing income response from {user_number}: {message_body}")
        try:
            income = float(message_body.replace('r', '').replace('R', '').strip())
            result = DataStore.store_income(user_number, income)
            logger.debug(f"Income stored for {user_number}: {result}")

            if result.get('error'):
                logger.error(f"Failed to store income for {user_number}: {result['error']}")
                MessageHandler.send_whatsapp_message(
                    user_number,
                    "We encountered an error saving your information. Please try again."
                )
                return

            MessageFlowHandler.handle_dependants_flow(user_number)
        except ValueError:
            logger.warning(f"Invalid income value provided by {user_number}: {message_body}")
            MessageHandler.send_whatsapp_message(
                user_number,
                "Please enter a valid number for your income"
            )

    @staticmethod
    def process_bureau_confirmation(user_number: str, message_body: str) -> None:
        """Process and store bureau confirmation."""
        logger.info(f"Processing bureau confirmation from {user_number}: {message_body}")
        confirmed = message_body.lower() in ['yes', '1', 'true', 'confirm']
        result = DataStore.store_bureau_confirmation(user_number, confirmed)
        logger.debug(f"Bureau confirmation stored for {user_number}: {result}")

        if result.get('error'):
            logger.error(f"Failed to store bureau confirmation for {user_number}: {result['error']}")
            MessageHandler.send_whatsapp_message(
                user_number,
                "We encountered an error saving your confirmation. Please try again."
            )
            return

        if confirmed:
            logger.info(f"Bureau confirmation successful for {user_number}, fetching savings summary")
            savings_summary = ClientDataHandler.get_savings_summary(user_number)
            MessageFlowHandler.handle_savings_summary(user_number, savings_summary)
        else:
            logger.info(f"Bureau confirmation declined for {user_number}, informing client")
            MessageHandler.send_whatsapp_message(
                user_number,
                "We'll need accurate bureau information to proceed. Please contact our support team for assistance."
            )

    @staticmethod
    def process_user_message(user_number: str, message_body: str, user_name: str) -> None:
        """Process incoming user message and manage conversation flow."""
        logger.info(f"Processing message from {user_name} ({user_number}): {message_body}")

        # Get previous messages for context
        previous_messages = DataStore.get_previous_messages(user_number)
        logger.debug(f"Previous messages for {user_number}: {previous_messages}")
        prev_message = previous_messages[0] if previous_messages else None

        if not prev_message:
            # New conversation
            logger.info(f"New conversation started by {user_number}, fetching client details")
            client_details = ClientDataHandler.get_client_details(user_number)
            user_name = client_details.get('FirstName', user_name)
            MessageFlowHandler.handle_initial_menu(user_number, user_name)
            return

        prev_content = prev_message.get('messageBody', '').lower()

        # Handle different conversation stages
        if "average monthly net income" in prev_content:
            MessageFlowHandler.process_income_response(user_number, message_body)
        elif "number of dependents" in prev_content:
            try:
                dependants = int(message_body.strip())
                result = DataStore.store_dependants(user_number, dependants)
                logger.debug(f"Dependants stored for {user_number}: {result}")

                if result.get('error'):
                    logger.error(f"Failed to store dependants for {user_number}: {result['error']}")
                    MessageHandler.send_whatsapp_message(
                        user_number,
                        "We encountered an error saving your information. Please try again."
                    )
                    return

                MessageFlowHandler.handle_marital_status_flow(user_number)
            except ValueError:
                logger.warning(f"Invalid dependants value provided by {user_number}: {message_body}")
                MessageHandler.send_whatsapp_message(
                    user_number,
                    "Please enter a valid number for your dependants"
                )
        elif "marital status" in prev_content:
            if message_body in [status.value for status in MaritalStatus]:
                result = DataStore.store_marital_status(user_number, message_body)
                logger.debug(f"Marital status stored for {user_number}: {result}")

                if result.get('error'):
                    logger.error(f"Failed to store marital status for {user_number}: {result['error']}")
                    MessageHandler.send_whatsapp_message(
                        user_number,
                        "We encountered an error saving your information. Please try again."
                    )
                    return

                bureau_summary = ClientDataHandler.get_bureau_summary(user_number)
                MessageFlowHandler.handle_bureau_summary(user_number, bureau_summary)
            else:
                logger.warning(f"Invalid marital status provided by {user_number}: {message_body}")
                MessageHandler.send_whatsapp_message(
                    user_number,
                    "Please select a valid marital status (1-3)"
                )
    @staticmethod
    def handle_bureau_request(user_number: str) -> None:
        logger.info(f"Handling bureau request for user: {user_number}")
        try:
            bureau_details = ClientDataHandler.get_bureau_details()
            score = bureau_details.get('score', 0)
            logger.debug(f"Retrieved bureau details: {bureau_details}")
            
            messages = [
                "That's great! Let's see if we can help you.",
                "Good News, we were able to verify your cellphone and ID number to the bureau",
                f"Your bureau score, as supplied by our bureau partner Vericred, is {score}. "
                f"Would you like to see what product offers DebtBusters could provide you?\n"
                "1. Yes\n2. No"
            ]

            for message in messages:
                logger.info(f"Sending message to {user_number}: {message}")
                MessageHandler.send_whatsapp_message(user_number, message)
                DataStore.store_message(
                    Config.PHONE_NUMBER_ID,
                    user_number,
                    message,
                    MessageDirection.OUTGOING
                )
        except Exception as e:
            logger.error(f"Error handling bureau request for {user_number}: {str(e)}")
            raise

    @staticmethod
    def handle_overdraft_check(user_number: str) -> None:
        logger.info(f"Handling overdraft check for user: {user_number}")
        try:
            response = "Do you have an Overdraft facility on your current bank account?"
            MessageHandler.send_whatsapp_message(user_number, response)
            DataStore.store_message(
                Config.PHONE_NUMBER_ID,
                user_number,
                response,
                MessageDirection.OUTGOING
            )
            logger.info(f"Sent overdraft check message to {user_number}")
        except Exception as e:
            logger.error(f"Error handling overdraft check for {user_number}: {str(e)}")
            raise

    @staticmethod
    def handle_savings_summary(user_number: str) -> None:
        logger.info(f"Handling savings summary for user: {user_number}")
        try:
            savings_data = ClientDataHandler.get_savings_summary()
            logger.debug(f"Savings data: {savings_data}")
            
            response = (
                f"Our client-centric approach involves consolidating all your debt, "
                f"resulting in a simplified single monthly payment.\n"
                f"You are currently paying {savings_data.get('current_payment')}\n"
                f"Your new monthly payment will be {savings_data.get('new_payment')}\n"
                f"This gives you a saving of {savings_data.get('savings')}"
            )
            MessageHandler.send_whatsapp_message(user_number, response)
            DataStore.store_message(
                Config.PHONE_NUMBER_ID,
                user_number,
                response,
                MessageDirection.OUTGOING
            )
            logger.info(f"Sent savings summary to {user_number}")
        except Exception as e:
            logger.error(f"Error handling savings summary for {user_number}: {str(e)}")
            raise

    @staticmethod
    def handle_pre_approval_summary(user_number: str) -> None:
        logger.info(f"Handling pre-approval summary for user: {user_number}")
        try:
            summary = ClientDataHandler.get_pre_approval_summary()
            logger.debug(f"Pre-approval summary data: {summary}")
            
            response = (
                f"Pre Approval\n"
                f"Savings on your monthly repayments: {summary.get('savings')}\n"
                f"Amount of Debt we are consolidating: {summary.get('debt')}\n"
                f"Amount remaining for your living expenses: {summary.get('living_expenses')}\n"
                f"Right now you need 196% of your monthly net income to cover your debt repayments. "
                f"We will bring that down to 43%."
            )
            MessageHandler.send_whatsapp_message(user_number, response)
            DataStore.store_message(
                Config.PHONE_NUMBER_ID,
                user_number,
                response,
                MessageDirection.OUTGOING
            )
            logger.info(f"Sent pre-approval summary to {user_number}")
        except Exception as e:
            logger.error(f"Error handling pre-approval summary for {user_number}: {str(e)}")
            raise

    @staticmethod
    def handle_contact_choice(user_number: str, choice: str) -> None:
        logger.info(f"Handling contact choice for user: {user_number}, choice: {choice}")
        try:
            methods = {
                ContactChoice.CALL.value: ("calling", "call"),
                ContactChoice.WHATSAPP.value: ("messaging", "message"),
                ContactChoice.EMAIL.value: ("emailing", "email")
            }
            
            if choice in methods:
                method, method2 = methods[choice]
                response = (
                    f"Keep your phone close. One of our Debt Experts will be {method} "
                    f"you within 5min. Please expect a {method2}.\n"
                    f"DebtBusters is South Africa's largest and most trusted Debt Management Company. "
                    f"We have helped over 150,000 people get their lives back on track."
                )
                MessageHandler.send_whatsapp_message(user_number, response)
                DataStore.store_message(
                    Config.PHONE_NUMBER_ID,
                    user_number,
                    response,
                    MessageDirection.OUTGOING
                )
                logger.info(f"Sent contact choice response to {user_number}")
        except Exception as e:
            logger.error(f"Error handling contact choice for {user_number}: {str(e)}")
            raise


@app.route('/webhook', methods=['GET', 'POST'])
def webhook():
    if request.method == 'GET':
        logger.info("Received GET request for webhook verification")
        token_sent = request.args.get('hub.verify_token')
        challenge = request.args.get('hub.challenge')
        if token_sent == Config.VERIFY_TOKEN:
            logger.info("Verification token matched")
            return str(challenge), 200
        logger.warning("Invalid verification token")
        return 'Invalid verification token', 403

    elif request.method == 'POST':
        logger.info("Received POST request for webhook")
        data = request.json
        logger.debug(f"Webhook POST data: {data}")
        if data and data.get("object") == "whatsapp_business_account":
            try:
                handle_incoming_message(data)
                logger.info("Successfully processed incoming WhatsApp message")
                return jsonify({"status": "success"}), 200
            except Exception as e:
                logger.error(f"Error processing webhook: {str(e)}")
                return jsonify({"status": "error", "message": str(e)}), 500
        
        logger.warning("Invalid request to webhook")
        return jsonify({"status": "invalid_request"}), 400

def handle_incoming_message(data: Dict[str, Any]) -> None:
    logger.info("Handling incoming message")
    try:
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                logger.debug(f"Processing entry change value: {value}")
                if "messages" in value and "contacts" in value:
                    process_message(value)
    except Exception as e:
        logger.error(f"Error handling incoming message: {str(e)}")
        raise

def process_message(value: Dict[str, Any]) -> None:
    logger.info("Processing message content")
    try:
        messages = value.get("messages", [])
        contacts = value.get("contacts", [])

        if not messages or not contacts:
            logger.warning("No messages or contacts found in incoming data")
            return

        message = messages[0]
        contact = contacts[0]

        user_number = contact.get("wa_id", "")
        user_name = contact.get("profile", {}).get("name", "Guest")
        logger.info(f"Message received from user: {user_number}, name: {user_name}")

        if message.get("type") != "text":
            logger.warning(f"Non-text message received from user: {user_number}")
            return

        message_body = message.get("text", {}).get("body", "").lower()
        message_id = message.get("id", "")

        # Check office hours
        current_hour = datetime.now().hour
        if current_hour < Config.OFFICE_HOURS_START or current_hour > Config.OFFICE_HOURS_END:
            logger.info(f"Office is closed. Current hour: {current_hour}")
            MessageHandler.send_whatsapp_message(
                user_number,
                "Our office is currently closed. Please reach out between 9 AM and 5 PM."
            )
            return
        
        if message_body == '1' or 'Apply':
            MessageFlowHandler.process_user_message(user_number,message_body,user_name,)
            MessageHandler.send_whatsapp_message(user_name,user_number)
            

        # Store incoming message
        logger.info(f"Storing incoming message from {user_number}: {message_body}")
        DataStore.store_message(
            user_number,
            Config.PHONE_NUMBER_ID,
            message_body,
            MessageDirection.INCOMING,
            message_id
        )
    except Exception as e:
        logger.error(f"Error processing message: {str(e)}")
        raise
    
# Run the Flask app
if __name__ == '__main__':
    app.run(debug=True)