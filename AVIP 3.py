import streamlit as st
from PIL import Image
import io
import cv2
import tempfile
import os
from azure.ai.vision.imageanalysis import ImageAnalysisClient
from azure.ai.vision.imageanalysis.models import VisualFeatures
from azure.core.credentials import AzureKeyCredential
from langchain_core.prompts import PromptTemplate
from langchain.chains import  LLMChain
from langchain_openai import AzureChatOpenAI
import azure.cognitiveservices.speech as speechsdk

# Azure Vision API endpoint and subscription key
azure_endpoint = "https://visionarycomputerai.cognitiveservices.azure.com/"
azure_subscription_key = "21867627e08a47b5a41df0daab9e161d"

# Azure Speech AI credentials
speech_key = "1c4060ae28d24c86b9593b40495f9e3f"
speech_region = "eastus"

client = ImageAnalysisClient(
       endpoint=azure_endpoint,
       credential=AzureKeyCredential(azure_subscription_key)
   )
   
# Azure open AI credentials   
llm = AzureChatOpenAI(
openai_api_key="da70b9da969f4ecfbe69deaa0b5a0247",
azure_endpoint="https://visionaryopenai2024.openai.azure.com/",
deployment_name="VisionaryOpenAI",
openai_api_type="azure",
openai_api_version="2024-02-15-preview"
)

template = PromptTemplate(
    input_variables=["captions"],
    template=
    """
    You are assisting a visually impaired person. Combine the following image captions into a single, concise sentence that fully describes the image. Avoid unnecessary repetition or adding details that are not in the captions. Focus on the key elements and provide a meaningful and unique description.
    Captions: {captions}
       
    """
)
# Create the LLM chain with the provided template and LLM
chain = LLMChain(llm=llm, prompt=template)

# Function to determine if the image is likely a document
def is_document_image(result):
   return result.read is not None and len(result.read.blocks) > 0

# Azure Vision Analysis Functions
def analyze_image(image_bytes, use_ocr=False):
   if use_ocr:
       visual_features = [VisualFeatures.READ]  # Use OCR for document images
   else:
       visual_features = [VisualFeatures.DENSE_CAPTIONS]  # Scene Analysis for non-documents
   result = client.analyze(
       image_data=image_bytes,
       visual_features=visual_features
   )
   return result
   
def convert_image_to_bytes(image):
   img_byte_arr = io.BytesIO()
   image.save(img_byte_arr, format=image.format)
   return img_byte_arr.getvalue()

# Process Video for Dense Captions
def analyze_video(video_file, frame_interval=30):
   cap = cv2.VideoCapture(video_file)
   frame_captions = []
   fps = cap.get(cv2.CAP_PROP_FPS)
   interval_frames = int(fps * frame_interval)
   while cap.isOpened():
       current_frame = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
       ret, frame = cap.read()
       if not ret:
           break
       if current_frame % interval_frames == 0:
           _, img_encoded = cv2.imencode('.jpg', frame)
           img_bytes = img_encoded.tobytes()
           result = analyze_image(img_bytes)
           if result.dense_captions is not None:
              frame_captions.extend([caption.text for caption in result.dense_captions.list])
           
   cap.release()
   refined_caption = refine_caption_with_llm(frame_captions)
   return refined_caption
   
# filter out redundant captions
def filter_redundant_captions(captions):
   filtered_captions = []
   seen_phrases = set()
   for caption in captions:
       if caption not in seen_phrases:
           filtered_captions.append(caption)
           seen_phrases.add(caption)
   return filtered_captions

def refine_caption_with_llm(captions):
   # Filter out redundant captions
   filtered_captions = filter_redundant_captions(captions)
   # Combine all filtered captions into a single string, separated by periods
   combined_captions = ". ".join(filtered_captions)
   # Run the LLM with the combined captions
   response = chain.run({"captions": combined_captions})
   # Clean up the response to remove any unnecessary prefixes or suffixes
   final_sentence = response.strip()
   return final_sentence

def text_to_speech(final_text):
   # Set up the Azure Speech configuration
   speech_config = speechsdk.SpeechConfig(subscription=speech_key, region=speech_region)
   audio_config = speechsdk.audio.AudioOutputConfig(use_default_speaker=True)
   # Initialize Speech Synthesizer
   synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=audio_config)
   # Synthesize the speech
   synthesizer.speak_text_async(final_text).get()  

# Function to capture voice input and convert it to text
def speech_to_text():
    # Set up the Azure Speech configuration
    speech_config = speechsdk.SpeechConfig(subscription=speech_key, region=speech_region)
    audio_config = speechsdk.audio.AudioConfig(use_default_microphone=True)
    speech_recognizer = speechsdk.SpeechRecognizer(speech_config=speech_config, audio_config=audio_config)
    speech_recognition_result = speech_recognizer.recognize_once_async().get()
    return speech_recognition_result.text

# Function to process question using the final processed text
def process_question_with_llm(question, final_text):
   question_template = PromptTemplate(
       input_variables=["final_text", "question"],
       template="""
       You are assisting a visually impaired person. You will be asked a question related to an image or video description. Please provide a short, clear answer, focusing only on the key information relevant to the question. Avoid adding any extra details or long explanations.
       Description: {final_text}
       Question: {question}
       """
   )
   question_chain = LLMChain(llm=llm, prompt=question_template)
   response = question_chain.run({"final_text": final_text, "question": question})
   return response.strip()   
   
# Streamlit UI
st.title("Assistant for Visually Impaired People")
st.write("Upload an image or a video via browser.")
uploaded_file = st.file_uploader("Choose an image or a video...", type=["jpg", "jpeg", "png", "mp4", "avi", "mov"])
# Initialize session state variables
if 'final_text' not in st.session_state:
   st.session_state.final_text = ""
if 'final_text_played' not in st.session_state:
   st.session_state.final_text_played = False
if 'analyzed' not in st.session_state:
   st.session_state.analyzed = False
   
if uploaded_file is not None:
   file_type = uploaded_file.type.split('/')[0]
   if not st.session_state.analyzed:  # Process only if not already analyzed
       if file_type == 'image':
           image = Image.open(uploaded_file)
           st.image(image, caption="Uploaded Image.", use_column_width=True)
           image_bytes = convert_image_to_bytes(image)
           text_to_speech("Image analysis is in progress. Please wait.")
           with st.spinner('Analyzing image...'):
               try:
                   # Analyze the image using OCR first to check if it's a document
                   result = analyze_image(image_bytes, use_ocr=True)
                   if is_document_image(result):
                       # If it's a document, process with OCR
                       st.session_state.final_text = "\n".join([line.text for block in result.read.blocks for line in block.lines])
                       st.write(st.session_state.final_text)
                       if not st.session_state.final_text_played:
                           text_to_speech(st.session_state.final_text)
                           st.session_state.final_text_played = True
                       st.session_state.analyzed = True
                       
                   else:
                       # If not a document, reprocess using Dense Captions
                       result = analyze_image(image_bytes, use_ocr=False)
                       captions = [caption.text for caption in result.dense_captions.list]
                       st.session_state.final_text  = refine_caption_with_llm(captions)
                       st.write(st.session_state.final_text )
                       if not st.session_state.final_text_played:
                           text_to_speech(st.session_state.final_text)
                           st.session_state.final_text_played = True
                       st.session_state.analyzed = True
               except Exception as e:
                   st.error(f"Error: {e}")
       elif file_type == 'video':
           text_to_speech("Video analysis is in progress. Please wait.")
           with st.spinner('Analyzing video...'):
               try:
                   with tempfile.NamedTemporaryFile(delete=False) as temp_file:
                       temp_file.write(uploaded_file.read())
                       temp_file_path = temp_file.name
                   st.video(uploaded_file)
                   st.session_state.final_text = analyze_video(temp_file_path)
                   st.write(st.session_state.final_text)
                   if not st.session_state.final_text_played:
                       text_to_speech(st.session_state.final_text)
                       st.session_state.final_text_played = True
                   st.session_state.analyzed = True
                   
               except Exception as e:
                   st.error(f"Error: {e}")

# Allow the user to ask a voice question
if st.button("Ask a question :studio_microphone:"):
   if st.session_state.final_text:
       question = speech_to_text()
       st.write(f"You asked: {question}")
       # Process the question using the final text and provide a response
       response = process_question_with_llm(question, st.session_state.final_text)
       st.write("Response:")
       st.write(response.strip())
       text_to_speech(response.strip())
   else:
       st.write("No description available to answer questions.")       
# CSS for responsive design
st.markdown(
   """
<style>
   [data-testid="stImage"], [data-testid="stVideo"] {
       max-width: 100%;
       height: auto;
       border-radius: 8px;
       box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
       margin: 10px 0;
   }
</style>
   """,
   unsafe_allow_html=True
)